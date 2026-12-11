from fastapi import FastAPI

app = FastAPI(
    title="ShopEasy RAG API",
    description="AI-powered customer support chatbot",
    version="1.0.0"
)

@app.get("/")
def home():
    return {
        "message": "Welcome to ShopEasy RAG API",
        "status": "Running"
    }

@app.get("/health")
def health():
    return {
        "status": "healthy"
    }