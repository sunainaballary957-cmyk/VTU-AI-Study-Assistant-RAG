import os
import sys
from flask import Flask, request, jsonify, render_template
from werkzeug.utils import secure_filename
from dotenv import load_dotenv

# Append utils directory to python path for direct imports
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), 'utils')))

# Import utilities
from pdf_loader import load_pdf, extract_text, create_chunks
from rag_engine import RAGEngine

# Load environment variables
load_dotenv()

app = Flask(__name__)

# Configurations
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'dev_vtu_study_assistant_secret_key')
app.config['UPLOAD_FOLDER'] = os.getenv('UPLOAD_FOLDER', 'uploads')
app.config['MAX_CONTENT_LENGTH'] = int(os.getenv('MAX_CONTENT_LENGTH', 10485760)) # Default 10MB
ALLOWED_EXTENSIONS = {'pdf'}

# Create uploads directory if it doesn't exist
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

# Initialize RAGEngine
rag_engine = RAGEngine(db_path=os.getenv('CHROMA_DB_PATH', 'vectorstore'))

# In-memory tracking of processed files metadata
uploaded_docs_cache = []

def allowed_file(filename):
    """
    Checks if file extension is PDF.
    """
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

@app.route('/')
def index():
    """
    Renders the main dashboard.
    """
    return render_template('index.html')

@app.route('/api/upload', methods=['POST'])
def upload_files():
    """
    API endpoint for handling PDF uploads, validation, text extraction, chunking, and ChromaDB storage.
    """
    global uploaded_docs_cache
    
    if 'files' not in request.files:
        return jsonify({"success": False, "error": "No file part in the request"}), 400
        
    files = request.files.getlist('files')
    if not files or files[0].filename == '':
        return jsonify({"success": False, "error": "No files selected for upload"}), 400
        
    processed_files = []
    total_chunks_created = 0
    
    for file in files:
        if not file:
            continue
            
        if not allowed_file(file.filename):
            return jsonify({"success": False, "error": f"File '{file.filename}' is not a PDF. Only PDFs are allowed."}), 400
            
        filename = secure_filename(file.filename)
        save_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        
        try:
            # Save PDF file to disk
            file.save(save_path)
            
            # Read, extract, and chunk
            pdf_reader = load_pdf(save_path)
            extracted_pages = extract_text(pdf_reader)
            file_chunks = create_chunks(extracted_pages)
            
            # Store in ChromaDB
            rag_engine.store_documents(file_chunks, filename)
            
            # Store in local cache
            uploaded_docs_cache.append({
                "filename": filename,
                "pages": len(extracted_pages)
            })
            total_chunks_created += len(file_chunks)
            
            processed_files.append({
                "filename": filename,
                "status": "success",
                "pages": len(extracted_pages),
                "chunks": len(file_chunks)
            })
        except Exception as e:
            # Cleanup saved file on failure
            if os.path.exists(save_path):
                os.remove(save_path)
            return jsonify({"success": False, "error": f"Error processing file '{file.filename}': {str(e)}"}), 500
            
    return jsonify({
        "success": True,
        "message": "Files processed and stored in ChromaDB successfully",
        "files": processed_files,
        "total_chunks": total_chunks_created
    })

@app.route('/ask', methods=['POST'])
def ask():
    """
    API endpoint for study assistant queries using the full RAG pipeline.
    
    Request:
    {
      "question": "What is virtualization?"
    }
    
    Response:
    {
      "answer": "...",
      "sources": [{"filename": "...", "page_number": ...}]
    }
    """
    data = request.get_json() or {}
    question = data.get("question", "").strip()
    
    if not question:
        return jsonify({"error": "Question cannot be empty"}), 400
        
    try:
        # Get answer and sources from RAGEngine
        result = rag_engine.answer_query(question)
        return jsonify({
            "answer": result["answer"],
            "sources": result["sources"]
        })
    except Exception as e:
        return jsonify({"error": f"Failed to retrieve answer: {str(e)}"}), 500

@app.route('/api/generate-study-aid', methods=['POST'])
def generate_study_aid():
    """
    API endpoint for generating study aids: summary, questions, MCQs, viva prep, interview prep, revision notes.
    
    Request:
    {
      "type": "summary" | "questions" | "mcqs" | "viva" | "interview" | "notes",
      "query": "optional topic name"
    }
    """
    data = request.get_json() or {}
    aid_type = data.get("type", "").strip()
    query = data.get("query", "").strip()
    
    if not aid_type:
        return jsonify({"error": "Study aid type must be specified"}), 400
        
    try:
        result = rag_engine.generate_study_aid(aid_type, query)
        return jsonify({
            "success": True,
            "answer": result["answer"],
            "sources": result["sources"]
        })
    except Exception as e:
        return jsonify({"error": f"Generation failed: {str(e)}"}), 500

@app.errorhandler(413)
def request_entity_too_large(error):
    return jsonify({"success": False, "error": "File size exceeds the 10MB limit."}), 413



if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
