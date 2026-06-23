import os
import uuid
import PyPDF2
from langchain_text_splitters import RecursiveCharacterTextSplitter

def load_pdf(file_path):
    """
    Opens and reads a PDF file using PyPDF2.
    Returns a PyPDF2.PdfReader object.
    Handles exceptions if the file is corrupted or not readable.
    """
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"PDF file not found at: {file_path}")
    
    try:
        # Open in binary read mode
        file = open(file_path, "rb")
        reader = PyPDF2.PdfReader(file)
        # Access pages to verify it's not corrupted
        _ = len(reader.pages)
        return reader
    except Exception as e:
        raise ValueError(f"Failed to load or parse PDF file (possibly corrupted): {str(e)}")

def extract_text(pdf_reader):
    """
    Extracts text from all pages in the PDF.
    Returns structured output: a list of dictionaries with 'page_number' and 'content'.
    """
    structured_content = []
    try:
        total_pages = len(pdf_reader.pages)
        for page_idx in range(total_pages):
            page = pdf_reader.pages[page_idx]
            page_text = page.extract_text() or ""
            # Preserve page numbers as 1-based index
            structured_content.append({
                "page_number": page_idx + 1,
                "content": page_text.strip()
            })
    except Exception as e:
        raise ValueError(f"Error extracting text from PDF: {str(e)}")
    
    return structured_content

def get_page_numbers(pdf_reader):
    """
    Returns the total number of pages in the PDF.
    """
    try:
        return len(pdf_reader.pages)
    except Exception as e:
        raise ValueError(f"Error getting page count: {str(e)}")

def create_chunks(extracted_data):
    """
    Chunks text using LangChain RecursiveCharacterTextSplitter.
    Chunk Size: 1000
    Chunk Overlap: 200
    
    Parameters:
    - extracted_data: List of dicts representing pages, e.g. [{"page_number": 1, "content": "..."}]
    
    Returns:
    - List of dicts containing chunk content, source page, chunk id, and metadata.
    """
    text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=1000,
        chunk_overlap=200,
        length_function=len
    )
    
    chunks = []
    for page_data in extracted_data:
        page_num = page_data["page_number"]
        page_text = page_data["content"]
        
        if not page_text:
            continue
            
        # Split the text on the page
        page_chunks = text_splitter.split_text(page_text)
        
        for chunk_idx, chunk_text in enumerate(page_chunks):
            # Create a unique chunk ID
            chunk_id = f"page_{page_num}_chunk_{chunk_idx}_{uuid.uuid4().hex[:8]}"
            chunks.append({
                "id": chunk_id,
                "content": chunk_text,
                "metadata": {
                    "source_page": page_num,
                    "chunk_id": chunk_id
                }
            })
            
    return chunks
