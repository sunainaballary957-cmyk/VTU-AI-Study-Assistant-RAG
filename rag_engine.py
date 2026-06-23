import os
import logging
import chromadb
from chromadb.config import Settings
import google.generativeai as genai
try:
    from utils.embedding_manager import EmbeddingManager
except ModuleNotFoundError:
    from embedding_manager import EmbeddingManager

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class RAGEngine:
    def __init__(self, db_path="vectorstore", model_name=None):
        """
        Initializes the RAG Engine:
        - Sets up local Sentence Transformers Embedding model.
        - Initializes the Chroma DB persistent collection.
        - Configures the Gemini API client.
        """
        self.db_path = db_path
        # Use GEMINI_MODEL from environment, fallback to gemini-1.5-flash (which has higher free tier RPM limits)
        self.gemini_model_name = model_name or os.getenv("GEMINI_MODEL", "gemini-1.5-flash")
        
        # Initialize embedding manager
        self.embedding_manager = EmbeddingManager()
        
        # Initialize ChromaDB & Gemini API
        self.initialize_db()
        self.initialize_model()

    def initialize_db(self):
        """
        Creates/connects to a persistent ChromaDB instance in the vectorstore directory.
        Creates or retrieves the 'vtu_study_collection' collection.
        """
        try:
            logger.info(f"Initializing persistent ChromaDB at: {self.db_path}")
            # Ensure path exists
            os.makedirs(self.db_path, exist_ok=True)
            
            # Persistent client configuration
            self.chroma_client = chromadb.PersistentClient(path=self.db_path)
            
            # Retrieve or create collection
            self.collection = self.chroma_client.get_or_create_collection(
                name="vtu_study_collection",
                metadata={"hnsw:space": "cosine"} # Use cosine similarity
            )
            logger.info("ChromaDB initialized successfully.")
        except Exception as e:
            logger.error(f"Error initializing ChromaDB: {str(e)}")
            raise e

    def initialize_model(self):
        """
        Configures Gemini API credentials.
        """
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key or api_key == "YOUR_GEMINI_API_KEY_HERE":
            logger.warning("GEMINI_API_KEY is not configured or still using default. Gemini API calls will fail.")
        else:
            logger.info("Initializing Gemini API Client.")
            genai.configure(api_key=api_key)

    def store_documents(self, chunks, filename):
        """
        Embeds and stores the extracted PDF document chunks in ChromaDB.
        
        Parameters:
        - chunks: List of dictionaries from pdf_loader: [{"id": ..., "content": ..., "metadata": ...}]
        - filename: Name of the source file.
        """
        if not chunks:
            logger.info("No chunks to store.")
            return
            
        try:
            logger.info(f"Storing {len(chunks)} document chunks in ChromaDB...")
            
            ids = []
            documents = []
            metadatas = []
            
            for chunk in chunks:
                ids.append(chunk["id"])
                documents.append(chunk["content"])
                metadatas.append({
                    "source_file": filename,
                    "page_number": chunk["metadata"]["source_page"],
                    "chunk_id": chunk["id"]
                })
                
            # Generate embeddings
            embeddings = self.embedding_manager.generate_embeddings(documents)
            
            # Upsert into ChromaDB
            self.collection.upsert(
                ids=ids,
                documents=documents,
                embeddings=embeddings,
                metadatas=metadatas
            )
            logger.info(f"Successfully stored {len(chunks)} chunks in ChromaDB.")
        except Exception as e:
            logger.error(f"Error storing documents in ChromaDB: {str(e)}")
            raise ValueError(f"Vector database storage error: {str(e)}")

    def similarity_search(self, query, top_k=5):
        """
        Queries ChromaDB collection to retrieve the top_k most similar chunks.
        
        Returns:
        - List of dicts representing match documents and metadata.
        """
        try:
            logger.info(f"Performing similarity search for query: '{query}'")
            # Generate query embedding
            query_embedding = self.embedding_manager.generate_embeddings([query])[0]
            
            results = self.collection.query(
                query_embeddings=[query_embedding],
                n_results=top_k
            )
            
            matched_chunks = []
            if results and results["documents"] and results["documents"][0]:
                for idx in range(len(results["documents"][0])):
                    matched_chunks.append({
                        "content": results["documents"][0][idx],
                        "metadata": results["metadatas"][0][idx] if results["metadatas"] else {},
                        "distance": results["distances"][0][idx] if "distances" in results and results["distances"] else 1.0
                    })
                    
            logger.info(f"Found {len(matched_chunks)} similar match segments.")
            return matched_chunks
        except Exception as e:
            logger.error(f"Error during similarity search: {str(e)}")
            return []

    def retrieve_context(self, query):
        """
        Retrieves the top 5 relevant context chunks from the vector database.
        """
        return self.similarity_search(query, top_k=5)

    def ask_gemini(self, prompt):
        """
        Invokes Google Gemini API with a system prompt context.
        Attempts to use the configured model, and falls back to other versions
        (e.g., gemini-2.5-flash, gemini-1.5-flash, gemini-pro) if 404/429 errors occur.
        """
        model_to_try = self.gemini_model_name
        fallback_models = ["gemini-2.5-flash", "gemini-1.5-flash", "gemini-pro"]
        
        # Ensure configured model is checked first
        if model_to_try not in fallback_models:
            fallback_models.insert(0, model_to_try)
        else:
            # Move configured model to front
            fallback_models.remove(model_to_try)
            fallback_models.insert(0, model_to_try)
            
        last_error = None
        for model_name in fallback_models:
            try:
                logger.info(f"Attempting Gemini generation with model: {model_name}...")
                model = genai.GenerativeModel(model_name)
                response = model.generate_content(prompt)
                return response.text.strip()
            except Exception as e:
                last_error = e
                logger.warning(f"Model {model_name} failed: {str(e)}. Trying next fallback...")
                
        logger.error(f"All Gemini models failed. Last error: {str(last_error)}")
        return f"Error: Failed to contact AI service ({str(last_error)}). Please verify your GEMINI_API_KEY in the .env file."

    def generate_answer(self, query, context_chunks):
        """
        Builds the prompt and requests the answer from Gemini using the specified rules.
        """
        if not context_chunks:
            return "Information not available in uploaded documents."
            
        # Build Context String
        context_str = ""
        for i, chunk in enumerate(context_chunks):
            source = chunk['metadata'].get('source_file', 'unknown')
            page = chunk['metadata'].get('page_number', 'unknown')
            context_str += f"[Document Section {i+1} | Source: {source} (Page {page})]:\n{chunk['content']}\n\n"
            
        # Construct Prompt Engineering guidelines
        prompt = f"""You are an educational study assistant helping a student with Visvesvaraya Technological University (VTU) curriculum materials.

Rules:
1. Answer the user's question ONLY using the provided retrieved context sections below.
2. If the answer is not contained in the context, respond exactly with: "Information not available in uploaded documents."
3. Do not hallucinate or use any outside knowledge.
4. Provide concise, clear, and educational answers suitable for study notes.

Retrieved Context:
{context_str}

User Question: {query}

Answer:"""
        
        return self.ask_gemini(prompt)

    def answer_query(self, query):
        """
        Executes the full RAG pipeline flow:
        1. Retrieve top 5 relevant chunks.
        2. Build context and call Gemini API.
        3. Extract citation sources.
        
        Returns:
        - Dict containing 'answer' and a list of 'sources'.
        """
        # Step 1 & 2: Retrieve Top 5 relevant chunks
        context_chunks = self.retrieve_context(query)
        
        # Step 3: Check context and get answer
        if not context_chunks:
            return {
                "answer": "Information not available in uploaded documents.",
                "sources": []
            }
            
        answer = self.generate_answer(query, context_chunks)
        
        # Step 4: Extract and deduplicate source page citations
        sources = []
        seen_sources = set()
        
        # If Gemini returned the negative answer, don't display sources as it wasn't found
        if "Information not available in uploaded documents" not in answer:
            for chunk in context_chunks:
                meta = chunk.get("metadata", {})
                file_name = meta.get("source_file")
                page_num = meta.get("page_number")
                if file_name and page_num:
                    source_key = f"{file_name}_page_{page_num}"
                    if source_key not in seen_sources:
                        seen_sources.add(source_key)
                        sources.append({
                            "filename": file_name,
                            "page_number": page_num
                        })
                        
        return {
            "answer": answer,
            "sources": sources
        }

    def generate_study_aid(self, aid_type, query=""):
        """
        Generates advanced study materials based on the stored knowledge chunks.
        Supports: 'summary', 'questions', 'mcqs', 'viva', 'interview', 'notes'
        """
        # Retrieve context relevant to the topic query (or default list if empty)
        search_query = query if query else "VTU syllabus key topics"
        context_chunks = self.retrieve_context(search_query)
        
        if not context_chunks:
            return {
                "answer": "No source materials uploaded yet. Please upload study materials (PDF) first.",
                "sources": []
            }
            
        context_str = ""
        for i, chunk in enumerate(context_chunks):
            source = chunk['metadata'].get('source_file', 'unknown')
            page = chunk['metadata'].get('page_number', 'unknown')
            context_str += f"[Section {i+1} | Source: {source} (Page {page})]:\n{chunk['content']}\n\n"

        prompts = {
            "summary": "Create a structured, detailed Module Summary with bullet points, main definitions, and core concepts. Group the summary by modules or logical subtopics.",
            "questions": "Generate 5-10 Important Questions based on the text. For each question, provide a detailed study answer and reference the source sections.",
            "mcqs": "Generate 5 Multiple Choice Questions (MCQs) with options A, B, C, and D. Clearly indicate the correct answer and a brief explanation for each.",
            "viva": "Generate 10 quick-fire Viva Questions with short, punchy answers that are useful for lab or oral examination prep.",
            "interview": "Generate 5 advanced Concept-based Interview Questions. Provide detailed technical answers, highlighting how to explain these concepts in job interviews.",
            "notes": "Create Revision Notes / Cheat Sheet. Use short bullets, highlight key terms, list key formulas (if any), and summarize core takeaways."
        }
        
        instruction = prompts.get(aid_type, prompts["summary"])
        
        prompt = f"""You are a Visvesvaraya Technological University (VTU) academic professor and study assistant.
Generate a structured study guide based ONLY on the context provided. Do not use external facts.

Action requested: {instruction}

Retrieved Context:
{context_str}

Please generate the response using neat and clean markdown formatting suitable for reading. Include page numbers and source filenames as inline citations where appropriate.

Output:"""

        answer = self.ask_gemini(prompt)
        
        # Collect sources
        sources = []
        seen = set()
        for chunk in context_chunks:
            meta = chunk.get("metadata", {})
            file_name = meta.get("source_file")
            page_num = meta.get("page_number")
            if file_name and page_num:
                s_key = f"{file_name}_page_{page_num}"
                if s_key not in seen:
                    seen.add(s_key)
                    sources.append({
                        "filename": file_name,
                        "page_number": page_num
                    })
                    
        return {
            "answer": answer,
            "sources": sources
        }

