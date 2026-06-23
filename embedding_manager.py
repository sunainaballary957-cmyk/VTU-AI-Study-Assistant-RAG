import logging
from sentence_transformers import SentenceTransformer

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class EmbeddingManager:
    def __init__(self, model_name="all-MiniLM-L6-v2"):
        """
        Initializes the SentenceTransformer embedding model.
        """
        try:
            logger.info(f"Loading embedding model: {model_name}...")
            self.model = SentenceTransformer(model_name)
            logger.info("Embedding model loaded successfully.")
        except Exception as e:
            logger.error(f"Error loading embedding model: {str(e)}")
            raise e

    def generate_embeddings(self, texts, batch_size=32):
        """
        Generates dense vector embeddings for a list of texts using batch processing.
        
        Parameters:
        - texts: List of strings to encode.
        - batch_size: Size of batches to use during encoding.
        
        Returns:
        - A list of embedding lists (floats).
        """
        if not texts:
            return []
            
        try:
            logger.info(f"Generating embeddings for {len(texts)} text segments in batches of {batch_size}...")
            # sentence-transformers encode method supports batching directly
            embeddings = self.model.encode(texts, batch_size=batch_size, show_progress_bar=False)
            # Convert NumPy arrays to standard Python lists
            embeddings_list = [emb.tolist() for emb in embeddings]
            logger.info(f"Successfully generated {len(embeddings_list)} embeddings.")
            return embeddings_list
        except Exception as e:
            logger.error(f"Failed to generate embeddings: {str(e)}")
            raise ValueError(f"Embedding generation error: {str(e)}")

    def save_embeddings(self, file_path, data):
        """
        Helper method to save generated embeddings (placeholder/debug utility).
        Generally ChromaDB handles database storage, but we expose this to satisfy project requirements.
        """
        try:
            import pickle
            logger.info(f"Saving embeddings and metadata to {file_path}...")
            with open(file_path, 'wb') as f:
                pickle.dump(data, f)
            logger.info("Embeddings saved successfully.")
            return True
        except Exception as e:
            logger.error(f"Failed to save embeddings: {str(e)}")
            raise IOError(f"Error saving embeddings to disk: {str(e)}")
