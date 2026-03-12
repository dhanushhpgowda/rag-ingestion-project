import os
from docx import Document
from pypdf import PdfReader
from tqdm import tqdm
from huggingface_hub import InferenceClient
from langchain_text_splitters import RecursiveCharacterTextSplitter
from transformers import AutoTokenizer
from pymilvus import connections, FieldSchema, CollectionSchema, DataType, Collection, utility

# --- 1. CONFIGURATION ---
HF_API_KEY = os.getenv("HF_API_KEY")
MODEL_ID = "sentence-transformers/all-mpnet-base-v2"
DIMENSION = 768
COLLECTION_NAME = "new_docs"

client = InferenceClient(api_key=HF_API_KEY)
tokenizer = AutoTokenizer.from_pretrained(MODEL_ID)

# --- 2. EXTRACTION ENGINE ---
def extract_text(file_path):
    ext = os.path.splitext(file_path)[1].lower()
    text = ""
    try:
        if ext == ".docx":
            doc = Document(file_path)
            text = "\n".join([p.text for p in doc.paragraphs])
        elif ext == ".pdf":
            reader = PdfReader(file_path)
            for page in reader.pages:
                text += (page.extract_text() or "") + "\n"
    except Exception as e:
        print(f"❌ Error reading {file_path}: {e}")
    return text

# --- 3. CHUNKER ---
def get_token_length(text):
    return len(tokenizer.encode(text))

splitter = RecursiveCharacterTextSplitter(
    chunk_size=500,
    chunk_overlap=20,
    length_function=get_token_length,
    separators=["\n\n", "\n", " ", ""]
)

# --- 4. INGESTION WORKFLOW ---
def run_ingestion(file_path):

    if not connections.has_connection("default"):
        connections.connect(host="milvus", port="19531")

    print(f"\n📂 Processing: {os.path.basename(file_path)}")

    raw_text = extract_text(file_path)
    if not raw_text.strip():
        print("⚠️ No text found.")
        # --- ALTERATION 1: Return an error dict if empty ---
        return {"status": "error", "message": "No text found"}

    chunks = splitter.split_text(raw_text)

    if not utility.has_collection(COLLECTION_NAME):
        fields = [
            FieldSchema(name="id", dtype=DataType.INT64, is_primary=True, auto_id=True),
            FieldSchema(name="vector", dtype=DataType.FLOAT_VECTOR, dim=DIMENSION),
            FieldSchema(name="text", dtype=DataType.VARCHAR, max_length=65535)
        ]
        schema = CollectionSchema(fields)
        collection = Collection(name=COLLECTION_NAME, schema=schema)

        collection.create_index(
            field_name="vector",
            index_params={
                "index_type": "HNSW",
                "metric_type": "COSINE",
                "params": {"M": 8, "efConstruction": 64}
            }
        )
    else:
        collection = Collection(COLLECTION_NAME)

    vectors, texts = [], []

    for chunk in tqdm(chunks, desc="🧠 Vectorizing", leave=False):
        vector = client.feature_extraction(chunk, model=MODEL_ID)
        vectors.append(vector)
        texts.append(chunk)

    collection.insert([vectors, texts])
    collection.flush()
    collection.load()

    # --- ALTERATION 2: Capture counts and RETURN data to the Frontend ---
    print(f"🚀 Stored {len(chunks)} chunks into Milvus!")
    
    return {
        "filename": os.path.basename(file_path),
        "chunks": len(chunks),              # How many pieces the file broke into
        "total_rows": collection.num_entities, # Total items now in Milvus
        "status": "success"
    }
