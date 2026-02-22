#!/usr/bin/env python3
"""
FastAPI Chat Endpoint using RAG + Web Search Agent
"""

from fastapi import FastAPI, HTTPException, File, UploadFile, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pathlib import Path
from pydantic import BaseModel
from typing import Dict, Any, Optional, AsyncGenerator, List
import logging
import json
import asyncio
from contextlib import asynccontextmanager

from agents.rag_web_agent import process_chat_query, ChatResponse, web_search
from services.conversation_service import conversation_service
from utils.online_file_extractor import OnlineFileExtractor, create_combined_query
from api.admin_endpoint import (
    get_conversation_stats, 
    get_token_usage_stats, 
    get_user_stats as admin_get_user_stats, 
    get_system_health, 
    get_admin_dashboard
)
import openai
import os

# Additional imports for indexing pipeline
from pathlib import Path as _Path
try:
    # Try package-style imports relative to project root
    from ScienceBridge_BE.shared.chromadb.enhanced_text_processor import EnhancedTextProcessor  # type: ignore
    from ScienceBridge_BE.shared.chromadb.mongo_processor import MongoDBProcessor  # type: ignore
    from ScienceBridge_BE.shared.chromadb.client import ChromaDBManager  # type: ignore
    from ScienceBridge_BE.shared.chromadb.operations import ChromaDBOperations  # type: ignore
    from ScienceBridge_BE.shared.chromadb.pipeline import ScienceBridgePipeline  # type: ignore
except Exception:
    # Fallback: add shared/chromadb to sys.path for direct imports
    import sys as _sys
    _PROJECT_ROOT = _Path(__file__).resolve().parents[3]  # .../ScienceBridge_BE
    _CHROMA_DIR = _PROJECT_ROOT / "shared" / "chromadb"
    if str(_CHROMA_DIR) not in _sys.path:
        _sys.path.insert(0, str(_CHROMA_DIR))
    from enhanced_text_processor import EnhancedTextProcessor  # type: ignore
    from mongo_processor import MongoDBProcessor  # type: ignore
    from client import ChromaDBManager  # type: ignore
    from operations import ChromaDBOperations  # type: ignore
    from pipeline import ScienceBridgePipeline  # type: ignore

try:
    from bson import ObjectId  # provided by pymongo
except Exception:
    ObjectId = None  # handle absence gracefully at runtime

logger = logging.getLogger(__name__)

# Simple in-memory job registry for background vectorization
_VECTORIZE_JOBS: Dict[str, Dict[str, Any]] = {}

# Request/Response models
class ChatRequest(BaseModel):
    """Chat request model"""
    query: str
    user_id: str  # Required for conversation management
    conversation_id: Optional[str] = None
    context: Optional[Dict[str, Any]] = None
    user_context: Optional[Dict[str, Any]] = None  # User role, preferences, etc.

class ChatResponseAPI(BaseModel):
    """API Chat response model"""
    success: bool
    response: str
    source: str
    conversation_id: Optional[str] = None
    context: Optional[Dict[str, Any]] = None
    error: Optional[str] = None
    file_info: Optional[Dict[str, Any]] = None  # File processing information
    patent_ids: List[str] = []  # List of patent IDs mentioned in the response
    patent_titles: List[str] = []  # List of patent titles corresponding to patent_ids

class FilterAnalysisRequest(BaseModel):
    """Filter analysis request model"""
    query: str

class FilterAnalysisResponse(BaseModel):
    """Filter analysis response model"""
    success: bool
    filters: Dict[str, List[str]]
    error: Optional[str] = None


# Initialize online file extractor
file_extractor = OnlineFileExtractor()

# OpenAI client setup
openai.api_key = os.getenv("OPENAI_API_KEY")

async def analyze_query_for_filters(query: str) -> Dict[str, List[str]]:
    """
    Analyze user query using OpenAI and return relevant ScienceBridge filters
    """
    
    filters_prompt = """
You are a filter analysis assistant for ScienceBridge, a platform for life sciences and medical device innovations. Given a user query, analyze it and return ALL relevant filters in JSON format. Include specific subcategories when applicable.

Available Filter Categories and Values:

**Main Sector:**
- Life Sciences
- Medical Devices

**Primary Therapeutic Area:**
- Autoimmune / Immunology
- Cardiovascular
- Dermatology
- Endocrine / Metabolism
- Gastrointestinal
- Hematology / Coagulation
- Infectious Disease (viral & non-viral)
- Musculoskeletal
- Neurology (neurodegenerative diseases)
- Oncology
- Ophthalmology
- Pain / Analgesia / Anesthesiology
- Pulmonary / Respiratory
- Psychiatry / Mental Health
- Rare Diseases / Orphan Diseases
- Renal / Urologic
- Rheumatology
- Vaccines
- Women's Health

**Oncology Subcategories:**
- Bladder Cancer
- Breast Cancer
- Colorectal Cancer
- Kidney (Renal Cell) Cancer
- Lung Cancer
- Lymphoma
- Pancreatic Cancer
- Prostate Cancer
- Skin Cancer
- Uterine Cancer
- Other Cancers

**Therapeutic Modalities:**
- Biologics
- Cell Therapy
- Gene Therapy
- Immunotherapies
- RNA Therapies
- Regenerative Medicine
- Small Molecules
- Other Modalities

**Biologics Subcategories:**
- Antibody-Drug Conjugates
- Bispecific Antibodies
- Biosimilars
- Fusion Proteins
- Monoclonal Antibodies
- Peptides
- Proteins
- Vaccines

**Cell Therapy Subcategories:**
- Allogeneic Cell Therapies
- Autologous Cell Therapies
- CAR T
- NK Cells
- Stem Cell Therapy

**Gene Therapy Subcategories:**
- Gene Addition
- Gene Delivery Systems
- Gene Editing

**Immunotherapies Subcategories:**
- Cancer Vaccines
- Checkpoint Inhibitors
- Combination Immunotherapies
- Cytokine Therapies
- TCR-based Therapies

**RNA Therapies Subcategories:**
- Antisense Oligonucleotides (ASO)
- microRNA
- mRNA
- Small Interfering RNA (siRNA)

**Regenerative Medicine Subcategories:**
- Bioprinting
- Engineered Organoids
- Gene Editing for Regeneration
- Stem Cell-Based Tissue Repair
- Tissue Scaffolds

**Small Molecules Subcategories:**
- Agonists
- Degraders
- Inhibitors
- Molecular Glues

**Other Modalities Subcategories:**
- Dendrimers & Polymers
- Drug Delivery Systems
- Microbiome Therapies
- Optogenetics / Neuromodulation

**Development Phase / Stage of Development:**
- Discovery & Early Research
- Hit & Lead Generation
- Preclinical Proof-of-Concept
- IND Preparation
- Preclinical Studies

**Discovery & Early Research Subcategories:**
- Discovery / Hypothesis
- Target Identification & Validation
- Validated Target

**Hit & Lead Generation Subcategories:**
- Hit Identification
- Lead Optimization

**Preclinical Proof-of-Concept Subcategories:**
- In Vitro Proof-of-Concept
- In Vivo Proof-of-Concept

**IND Preparation Subcategories:**
- IND Enabling Studies

**Preclinical Studies Subcategories:**
- Immunogenicity
- In vitro
- In vivo
- Pharmacodynamics
- Pharmacokinetics
- Toxicology

**Methodologies / Research Platforms:**
- Artificial Intelligence & Computational Platforms
- Diagnostics
- Drug Delivery Systems
- Drug Discovery Platforms
- Omics Platforms
- Research Tools
- Stem Cells & Organoids

**Artificial Intelligence & Computational Platforms Subcategories:**
- Digital Pathology / Diagnostic AI
- Drug Discovery Algorithms
- Generative Chemistry / Molecular Design
- Machine Learning for Omics or Imaging
- Predictive Modeling (e.g., QSAR, DTI models)
- Other AI / Computational platforms

**Diagnostics Subcategories:**
- Imaging Agents
- Molecular Diagnostics

**Drug Delivery Systems Subcategories:**
- Liposomes
- Nanoparticles
- Viral Vectors

**Omics Platforms Subcategories:**
- Genomics
- Metabolomics
- Proteomics

**Research Tools Subcategories:**
- Antibody-based tools
- DNA sequencing and analysis
- CRISPR
- Microfluidics
- Optical Biosensing and Analytics
- Organ on Chip
- Organoids and Assembloids (for modeling & screening)
- Target Identification & High-Throughput Screening

**Stem Cells & Organoids Subcategories:**
- Organoids and Assembloids (as therapeutic platforms)

**Intellectual Property Classification:**
- Application Type
- Patent Metadata

**Application Type Subcategories:**
- Continuation
- Design Patent
- Non-Provisional Patent
- PCT Application
- Provisional Patent
- Utility Patent

**Patent Metadata Subcategories:**
- Filing Year
- Key CPC/IPC Codes

**Developer Type:**
- Academic University
- Biotech Company
- Contract Research / Manufacturing Organization (CRO / CDMO)
- Government Agency
- Hospital / Medical Center
- Investor / Venture Fund
- Medical Device Company
- Pharma Company
- Professional Services / Consulting (e.g., IP law firms)
- Public / Non-Profit Organization
- Research Institute
- Start-up / Spin-out
- Supplier / Reagent Vendor

**IP Status:**
- Abandoned (voluntary or due to missed deadlines)
- Active (in force)
- Expired – Fee related
- Expired – Lifetime
- Granted
- Pending
- Withdrawn

**Spinout Status:**
- Active Spinout Company
- None
- Pre-Spinout

**Licensing Intent:**
- Available for Licensing
- Collaboration Only
- Exclusive Deal in Negotiation
- Licensed

**Country / Region:**
- Australia
- Brazil
- Canada
- China
- EU5 (France, Germany, Italy, Spain, United Kingdom)
- India
- Israel
- Japan
- Korea
- Latin America
- Mexico
- Singapore
- Switzerland
- United States
- Middle East & North Africa (MENA)
- Other Asia Pacific
- Other Europe

**Time Period:**
- Date Range

INSTRUCTIONS:
1. Analyze the user query comprehensively
2. Return ALL relevant filters and subcategories that match the query
3. Include specific subcategories when the query is specific (e.g., if query mentions "breast cancer", include both "Oncology" and "Breast Cancer")
4. For time-related queries, extract years/dates and put them in "Time Period" in date range format: ["DD/MM/YYYY-DD/MM/YYYY"] after analyzing what range of time is being asked for
5. Return minimum 1 filter, maximum all that are relevant
6. Use exact filter names as provided above

Example output format:
{
    "Main Sector": ["Life Sciences"],
    "Primary Therapeutic Area": ["Neurology (neurodegenerative diseases)"],
    "Therapeutic Modalities": ["Small Molecules"],
    "Small Molecules Subcategories": ["Inhibitors"],
    "Development Phase / Stage of Development": ["Discovery & Early Research"],
    "Methodologies / Research Platforms": ["Artificial Intelligence & Computational Platforms"],
    "Artificial Intelligence & Computational Platforms Subcategories": ["Drug Discovery Algorithms"],
    "Developer Type": ["Biotech Company"],
    "Time Period": ["01/01/2024-01/01/2025"]
}

User Query: """

    try:
        response = openai.chat.completions.create(
            model="gpt-3.5-turbo",
            messages=[
                {"role": "system", "content": filters_prompt},
                {"role": "user", "content": query}
            ],
            temperature=0.1,
            max_tokens=1000
        )
        
        # Parse the JSON response
        content = response.choices[0].message.content.strip()
        
        # Remove any markdown formatting if present
        if content.startswith("```json"):
            content = content[7:-3].strip()
        elif content.startswith("```"):
            content = content[3:-3].strip()
        
        filters = json.loads(content)
        return filters
        
    except Exception as e:
        logger.error(f"Error analyzing query for filters: {e}")
        return {}

@asynccontextmanager
async def lifespan(_: FastAPI):
    """Application lifespan manager"""
    logger.info("🚀 Starting RAG + Web Search Chat API...")
    
    # Pre-initialize ChromaDB client for better performance
    try:
        from agents.rag_web_agent import get_global_chromadb_manager
        logger.info("🔧 Pre-initializing ChromaDB client...")
        get_global_chromadb_manager()
        logger.info("✅ ChromaDB client pre-initialized successfully")
    except Exception as e:
        logger.error(f"❌ Failed to pre-initialize ChromaDB client: {e}")
    
    yield
    logger.info("🛑 Shutting down RAG + Web Search Chat API...")

# Create FastAPI app
app = FastAPI(
    title="ScienceBridge RAG + Web Search Chat API",
    description="Intelligent chat API that uses RAG for patent search and web search as fallback",
    version="1.0.0",
    lifespan=lifespan
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, specify actual origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount static files
app.mount("/static", StaticFiles(directory="."), name="static")

@app.get("/", response_class=HTMLResponse)
async def root():
    """Serve the chat interface"""
    html_file = Path(__file__).parent.parent / "test_chat_interface.html"
    if html_file.exists():
        try:
            return HTMLResponse(content=html_file.read_text(encoding='utf-8'), status_code=200)
        except UnicodeDecodeError:
            # Fallback to latin-1 if utf-8 fails
            return HTMLResponse(content=html_file.read_text(encoding='latin-1'), status_code=200)
    else:
        return HTMLResponse(content="""
        <!DOCTYPE html>
        <html>
        <head><title>ScienceBridge Chat API</title></head>
        <body>
            <h1>ScienceBridge RAG + Web Search Chat API</h1>
            <p>Chat interface not found. Please check if test_chat_interface.html exists.</p>
            <p><a href="/health">Health Check</a></p>
        </body>
        </html>
        """, status_code=200)

@app.get("/api")
async def api_info():
    """API information endpoint"""
    return {
        "message": "ScienceBridge RAG + Web Search Chat API",
        "version": "1.0.0",
        "status": "active",
        "features": [
            "Text-only chat (JSON or form)",
            "Optional file upload (.txt, .pdf, .doc, .docx)", 
            "Free online file extraction",
            "Intelligent routing (RAG/Web search)",
            "Conversation management"
        ],
        "endpoints": {
            "chat_streaming": "POST /chat (supports JSON or form with optional file)",
            "chat_sync": "POST /chat/sync (supports JSON or form with optional file)",
            "conversations": "/conversations",
            "health": "/health",
            "filters": {
                "analyze": "POST /analyze-filters",
                "categories": "GET /filters/categories",
                "search": "GET /filters/search",
                "popular": "GET /filters/popular"
            },
            "chromadb": {
                "index_ip": "POST /pipeline/index-ip/{ip_id}",
                "get_chunks": "GET /chromadb/chunks",
                "get_ips": "GET /chromadb/ips",
                "chunks_viewer": "GET /chromadb/chunks/viewer",
                "clear_database": "DELETE /chromadb/clear (⚠️ WARNING: Deletes all data)"
            },
            "admin": {
                "conversation_stats": "/admin/conversation-stats",
                "token_usage": "/admin/token-usage", 
                "user_stats": "/admin/user/{user_id}/stats",
                "system_health": "/admin/system-health",
                "dashboard": "/admin/dashboard"
            }
        }
    }

@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "service": "rag-web-chat-api",
        "timestamp": "2024-01-01T00:00:00Z"  # You can use actual timestamp
    }

@app.get("/conversation/{conversation_id}/history")
async def get_conversation_history(conversation_id: str, user_id: str = None):
    """Get conversation history for a specific conversation"""
    try:
        if not conversation_id:
            raise HTTPException(status_code=400, detail="Conversation ID is required")
        
        # Get conversation messages
        messages = await conversation_service.get_conversation_messages(
            conversation_id=conversation_id,
            user_id=user_id,
            limit=100,  # Get more messages for history
            offset=0
        )
        
        # Convert messages to API format
        history = []
        for msg in messages:
            history.append({
                "id": str(msg.id),
                "role": msg.role,
                "content": msg.content,
                "timestamp": msg.created_at.isoformat() if hasattr(msg, 'created_at') else None,
                "metadata": getattr(msg, 'metadata', {})
            })
        
        return {
            "success": True,
            "conversation_id": conversation_id,
            "message_count": len(history),
            "messages": history
        }
        
    except Exception as e:
        logger.error(f"Error getting conversation history: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to retrieve conversation history: {str(e)}")

@app.get("/user/{user_id}/conversations")
async def get_user_conversations(user_id: str, limit: int = 20, offset: int = 0):
    """Get all conversations for a user"""
    try:
        if not user_id:
            raise HTTPException(status_code=400, detail="User ID is required")
        
        # Get user conversations
        conversations = await conversation_service.get_user_conversations(
            user_id=user_id,
            limit=limit,
            offset=offset
        )
        
        # Convert conversations to API format
        conversation_list = []
        for conv in conversations:
            conversation_list.append({
                "id": str(conv.id),
                "title": conv.title,
                "created_at": conv.created_at.isoformat() if hasattr(conv, 'created_at') else None,
                "updated_at": conv.updated_at.isoformat() if hasattr(conv, 'updated_at') else None,
                "message_count": conv.metadata.total_messages if hasattr(conv, 'metadata') and hasattr(conv.metadata, 'total_messages') else 0,
                "metadata": getattr(conv, 'metadata', {})
            })
        
        return {
            "success": True,
            "user_id": user_id,
            "conversation_count": len(conversation_list),
            "conversations": conversation_list
        }
        
    except Exception as e:
        logger.error(f"Error getting user conversations: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to retrieve user conversations: {str(e)}")

# Admin endpoints
@app.get("/admin/conversation-stats")
async def admin_conversation_stats(days: int = 30):
    """Get conversation statistics"""
    return await get_conversation_stats(days)

@app.get("/admin/token-usage")
async def admin_token_usage(days: int = 30):
    """Get OpenAI token usage statistics"""
    return await get_token_usage_stats(days)

@app.get("/admin/user/{user_id}/stats")
async def admin_user_stats(user_id: str, days: int = 30):
    """Get statistics for a specific user"""
    return await admin_get_user_stats(user_id, days)

@app.get("/admin/system-health")
async def admin_system_health():
    """Get system health metrics"""
    return await get_system_health()

@app.get("/admin/dashboard")
async def admin_dashboard(days: int = 30):
    """Get comprehensive admin dashboard data"""
    return await get_admin_dashboard(days)

@app.post("/analyze-filters", response_model=FilterAnalysisResponse)
async def analyze_filters_endpoint(request: FilterAnalysisRequest):
    """
    Analyze user query and return relevant ScienceBridge filters
    
    Args:
        request: FilterAnalysisRequest with user query
        
    Returns:
        FilterAnalysisResponse with categorized filters
    """
    try:
        logger.info(f"🔍 Analyzing query for filters: {request.query[:100]}...")
        
        # Analyze the query using OpenAI
        filters = await analyze_query_for_filters(request.query)
        
        return FilterAnalysisResponse(
            success=True,
            filters=filters
        )
        
    except Exception as e:
        logger.error(f"❌ Filter analysis error: {e}")
        return FilterAnalysisResponse(
            success=False,
            filters={},
            error=str(e)
        )

@app.get("/filters/categories")
async def get_filter_categories():
    """
    Get all available filter categories and their values
    
    Returns:
        Dictionary of filter categories with their possible values
    """
    try:
        filter_categories = {
            "Main Sector": [
                "Life Sciences",
                "Medical Devices"
            ],
            "Primary Therapeutic Area": [
                "Autoimmune / Immunology",
                "Cardiovascular",
                "Dermatology",
                "Endocrine / Metabolism",
                "Gastrointestinal",
                "Hematology / Coagulation",
                "Infectious Disease (viral & non-viral)",
                "Musculoskeletal",
                "Neurology (neurodegenerative diseases)",
                "Oncology",
                "Ophthalmology",
                "Pain / Analgesia / Anesthesiology",
                "Pulmonary / Respiratory",
                "Psychiatry / Mental Health",
                "Rare Diseases / Orphan Diseases",
                "Renal / Urologic",
                "Rheumatology",
                "Vaccines",
                "Women's Health"
            ],
            "Oncology Subcategories": [
                "Bladder Cancer",
                "Breast Cancer",
                "Colorectal Cancer",
                "Kidney (Renal Cell) Cancer",
                "Lung Cancer",
                "Lymphoma",
                "Pancreatic Cancer",
                "Prostate Cancer",
                "Skin Cancer",
                "Uterine Cancer",
                "Other Cancers"
            ],
            "Therapeutic Modalities": [
                "Biologics",
                "Cell Therapy",
                "Gene Therapy",
                "Immunotherapies",
                "RNA Therapies",
                "Regenerative Medicine",
                "Small Molecules",
                "Other Modalities"
            ],
            "Biologics Subcategories": [
                "Antibody-Drug Conjugates",
                "Bispecific Antibodies",
                "Biosimilars",
                "Fusion Proteins",
                "Monoclonal Antibodies",
                "Peptides",
                "Proteins",
                "Vaccines"
            ],
            "Cell Therapy Subcategories": [
                "Allogeneic Cell Therapies",
                "Autologous Cell Therapies",
                "CAR T",
                "NK Cells",
                "Stem Cell Therapy"
            ],
            "Gene Therapy Subcategories": [
                "Gene Addition",
                "Gene Delivery Systems",
                "Gene Editing"
            ],
            "Immunotherapies Subcategories": [
                "Cancer Vaccines",
                "Checkpoint Inhibitors",
                "Combination Immunotherapies",
                "Cytokine Therapies",
                "TCR-based Therapies"
            ],
            "RNA Therapies Subcategories": [
                "Antisense Oligonucleotides (ASO)",
                "microRNA",
                "mRNA",
                "Small Interfering RNA (siRNA)"
            ],
            "Regenerative Medicine Subcategories": [
                "Bioprinting",
                "Engineered Organoids",
                "Gene Editing for Regeneration",
                "Stem Cell-Based Tissue Repair",
                "Tissue Scaffolds"
            ],
            "Development Stage": [
                "Preclinical",
                "Phase I",
                "Phase II",
                "Phase III",
                "Approved",
                "Market"
            ],
            "Technology Readiness Level": [
                "TRL 1-2: Basic Research",
                "TRL 3-4: Applied Research",
                "TRL 5-6: Technology Development",
                "TRL 7-8: System Development",
                "TRL 9: System Operation"
            ],
            "Intellectual Property Status": [
                "Patent Pending",
                "Patented",
                "Trade Secret",
                "Open Source",
                "Licensed"
            ],
            "Geographic Region": [
                "North America",
                "Europe",
                "Asia-Pacific",
                "Latin America",
                "Middle East & Africa"
            ],
            "Time Period": [
                "Last 6 months",
                "Last year",
                "Last 2 years",
                "Last 5 years",
                "Custom date range"
            ]
        }
        
        return {
            "success": True,
            "categories": filter_categories,
            "total_categories": len(filter_categories),
            "total_filters": sum(len(values) for values in filter_categories.values())
        }
        
    except Exception as e:
        logger.error(f"❌ Error getting filter categories: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get filter categories: {str(e)}")

@app.get("/filters/search")
async def search_filters(query: str = "", category: str = None, limit: int = 50):
    """
    Search for specific filters based on query and category
    
    Args:
        query: Search query string
        category: Optional category to search within
        limit: Maximum number of results to return
        
    Returns:
        List of matching filters
    """
    try:
        # Get all filter categories
        categories_response = await get_filter_categories()
        all_categories = categories_response["categories"]
        
        results = []
        
        # Search through categories
        for cat_name, values in all_categories.items():
            # Skip if category filter is specified and doesn't match
            if category and cat_name.lower() != category.lower():
                continue
                
            # Search within values
            for value in values:
                if not query or query.lower() in value.lower():
                    results.append({
                        "category": cat_name,
                        "value": value,
                        "match_score": _calculate_match_score(query, value) if query else 1.0
                    })
        
        # Sort by match score and limit results
        results.sort(key=lambda x: x["match_score"], reverse=True)
        results = results[:limit]
        
        return {
            "success": True,
            "query": query,
            "category": category,
            "results": results,
            "total_found": len(results)
        }
        
    except Exception as e:
        logger.error(f"❌ Error searching filters: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to search filters: {str(e)}")

def _calculate_match_score(query: str, value: str) -> float:
    """Calculate match score between query and filter value"""
    if not query:
        return 1.0
    
    query_lower = query.lower()
    value_lower = value.lower()
    
    # Exact match gets highest score
    if query_lower == value_lower:
        return 1.0
    
    # Starts with query gets high score
    if value_lower.startswith(query_lower):
        return 0.9
    
    # Contains query gets medium score
    if query_lower in value_lower:
        return 0.7
    
    # Word boundary match gets lower score
    words = value_lower.split()
    query_words = query_lower.split()
    
    for q_word in query_words:
        for word in words:
            if q_word in word or word in q_word:
                return 0.5
    
    return 0.0

@app.get("/filters/popular")
async def get_popular_filters(limit: int = 20):
    """
    Get most popular/commonly used filters
    
    Args:
        limit: Maximum number of popular filters to return
        
    Returns:
        List of popular filters
    """
    try:
        # This would ideally come from analytics data
        # For now, return some commonly used filters
        popular_filters = [
            {"category": "Main Sector", "value": "Life Sciences", "usage_count": 150},
            {"category": "Primary Therapeutic Area", "value": "Oncology", "usage_count": 120},
            {"category": "Primary Therapeutic Area", "value": "Cardiovascular", "usage_count": 95},
            {"category": "Therapeutic Modalities", "value": "Biologics", "usage_count": 88},
            {"category": "Primary Therapeutic Area", "value": "Neurology (neurodegenerative diseases)", "usage_count": 75},
            {"category": "Oncology Subcategories", "value": "Breast Cancer", "usage_count": 70},
            {"category": "Therapeutic Modalities", "value": "Cell Therapy", "usage_count": 65},
            {"category": "Primary Therapeutic Area", "value": "Autoimmune / Immunology", "usage_count": 60},
            {"category": "Therapeutic Modalities", "value": "Gene Therapy", "usage_count": 55},
            {"category": "Oncology Subcategories", "value": "Lung Cancer", "usage_count": 50},
            {"category": "Development Stage", "value": "Preclinical", "usage_count": 45},
            {"category": "Primary Therapeutic Area", "value": "Infectious Disease (viral & non-viral)", "usage_count": 40},
            {"category": "Therapeutic Modalities", "value": "Immunotherapies", "usage_count": 35},
            {"category": "Oncology Subcategories", "value": "Prostate Cancer", "usage_count": 30},
            {"category": "Primary Therapeutic Area", "value": "Rare Diseases / Orphan Diseases", "usage_count": 25},
            {"category": "Therapeutic Modalities", "value": "RNA Therapies", "usage_count": 20},
            {"category": "Development Stage", "value": "Phase I", "usage_count": 18},
            {"category": "Primary Therapeutic Area", "value": "Pulmonary / Respiratory", "usage_count": 15},
            {"category": "Therapeutic Modalities", "value": "Regenerative Medicine", "usage_count": 12},
            {"category": "Development Stage", "value": "Phase II", "usage_count": 10}
        ]
        
        return {
            "success": True,
            "popular_filters": popular_filters[:limit],
            "total_returned": min(limit, len(popular_filters))
        }
        
    except Exception as e:
        logger.error(f"❌ Error getting popular filters: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get popular filters: {str(e)}")

async def stream_chat_response(
    query: str,
    conversation_id: Optional[str],
    user_id: str,
    file_data: Optional[Dict[str, Any]] = None,
    user_context: Optional[Dict[str, Any]] = None
) -> AsyncGenerator[str, None]:
    """
    Stream chat response in real-time
    
    Args:
        query: User's query
        
    Yields:
        Server-sent events with streaming response
    """
    # Allow longer processing to avoid last‑second cancellations (configurable via env)
    max_wait_time = int(os.getenv("CHAT_STREAM_MAX_WAIT_SECS", "900"))  # default 15 minutes

    task: Optional[asyncio.Task] = None
    try:
        logger.info(f"📝 Starting streaming response for: {query[:50]}...")
        
        # Handle file data if provided
        processed_query = query
        if file_data and file_data.get("success"):
            filename = file_data["filename"]
            yield f"data: {json.dumps({'type': 'status', 'message': f'Processing file: {filename}...', 'status': 'file_processing'})}\n\n"
            processed_query = create_combined_query(query, file_data)
            yield f"data: {json.dumps({'type': 'status', 'message': 'File processed, analyzing combined query...', 'status': 'analysis'})}\n\n"
            await asyncio.sleep(0.2)
        
        # Send initial status
        yield f"data: {json.dumps({'type': 'status', 'message': 'Processing your query...', 'status': 'thinking'})}\n\n"
        
        # Add a small delay to show streaming effect
        await asyncio.sleep(0.1)
        
        # Send RAG search status
        yield f"data: {json.dumps({'type': 'status', 'message': 'Searching patent database...', 'status': 'searching'})}\n\n"
        
        # Load conversation history explicitly like the example
        conversation_history = []
        if conversation_id and user_id:
            try:
                from services.conversation_service import conversation_service
                messages = await conversation_service.get_conversation_messages(
                    conversation_id=conversation_id,
                    user_id=user_id,
                    limit=20  # Get last 20 messages for better context
                )
                # Convert messages to history format that agent can understand
                for msg in messages:
                    role = "user" if msg.role == "user" else "assistant"
                    conversation_history.append({
                        "role": role,
                        "content": msg.content,
                        "timestamp": msg.created_at.isoformat() if hasattr(msg, 'created_at') else None,
                        "metadata": getattr(msg, 'metadata', {})  # Include metadata for context
                    })
                logger.info(f"📚 Loaded {len(conversation_history)} messages for context")
            except Exception as e:
                logger.warning(f"⚠️ Could not load conversation history: {e}")
        
        # Process the query using the intelligent agent with explicit context.
        # Run in a background task so we can emit keepalive pings while it runs.
        task = asyncio.create_task(
            process_chat_query(
                processed_query,
                user_id=user_id,
                conversation_id=conversation_id,
                message_history=conversation_history,
                user_context=user_context,
            )
        )

        keepalive_counter = 0
        start_time = asyncio.get_event_loop().time()
        
        while not task.done():
            elapsed = asyncio.get_event_loop().time() - start_time
            if elapsed > max_wait_time:
                logger.error(f"❌ Task timeout after {max_wait_time} seconds")
                task.cancel()
                yield f"data: {json.dumps({'type': 'error', 'error': 'Request timeout', 'message': 'The request took too long to process. Please try again.'})}\n\n"
                return
            
            keepalive_counter += 1
            yield f"data: {json.dumps({'type': 'keepalive', 'message': 'Still working...' , 'seq': keepalive_counter})}\n\n"
            await asyncio.sleep(1.0)

        logger.info("✅ Agent task completed, retrieving response...")
        try:
            # If task is already done, get result directly without await
            if task.done():
                logger.info("📋 Task is done, getting result...")
                try:
                    # Check for exception first
                    exception = task.exception()
                    if exception:
                        raise exception
                    agent_response: ChatResponse = task.result()
                    logger.info(f"✅ Agent response retrieved via result(). Source: {agent_response.source}, Response length: {len(agent_response.response) if agent_response.response else 0}")
                except Exception as result_error:
                    logger.error(f"❌ Error getting task result: {result_error}", exc_info=True)
                    # Rethrow to catch block below
                    raise result_error
            else:
                # This branch should not be reached due to while loop above, but for safety
                logger.info("⏳ Task not done yet (unexpected), waiting...")
                agent_response: ChatResponse = await asyncio.wait_for(task, timeout=10.0)
                logger.info(f"✅ Agent response retrieved. Source: {agent_response.source}, Response length: {len(agent_response.response) if agent_response.response else 0}")
        except asyncio.TimeoutError:
            logger.error(f"❌ Timeout waiting for agent response")
            yield f"data: {json.dumps({'type': 'error', 'error': 'Response timeout', 'message': 'The response took too long to retrieve. Please try again.'})}\n\n"
            return
        except asyncio.CancelledError:
            logger.error("❌ Streaming task cancelled before completion")
            yield f"data: {json.dumps({'type': 'error', 'error': 'Request cancelled', 'message': 'The request was cancelled before completion.'})}\n\n"
            return
        except Exception as e:
            logger.error(f"❌ Streaming error while awaiting agent response: {e}", exc_info=True)
            yield f"data: {json.dumps({'type': 'error', 'error': str(e), 'message': 'Sorry, I encountered an error processing your request.'})}\n\n"
            return
        
        # Send source information
        logger.info("📤 Sending source information...")
        try:
            yield f"data: {json.dumps({'type': 'source', 'source': agent_response.source, 'context': agent_response.context_used, 'patent_ids': agent_response.patent_ids, 'patent_titles': agent_response.patent_titles})}\n\n"
            logger.info("✅ Source information sent")
        except Exception as e:
            logger.error(f"❌ Error sending source information: {e}", exc_info=True)
            yield f"data: {json.dumps({'type': 'error', 'error': str(e), 'message': 'Error sending source information'})}\n\n"
            return
        
        # Validate response before streaming
        response_text = agent_response.response
        if not response_text:
            logger.error(f"❌ Empty or None response from agent. Source: {agent_response.source}, Response type: {type(response_text)}")
            error_message = "I apologize, but I encountered an issue generating a response. Please try again."
            yield f"data: {json.dumps({'type': 'content', 'chunk': error_message})}\n\n"
            yield f"data: {json.dumps({'type': 'complete', 'message': 'Response completed with error', 'conversation_id': agent_response.conversation_id})}\n\n"
            return
        
        logger.info(f"📤 Starting to stream response: {len(response_text)} characters")
        
        # Stream the response in chunks
        chunk_size = 150  # Characters per chunk - increased for faster streaming
        first_chunk_sent = False
        chunk_count = 0
        
        try:
            for i in range(0, len(response_text), chunk_size):
                chunk = response_text[i:i + chunk_size]
                chunk_json = json.dumps({'type': 'content', 'chunk': chunk})
                yield f"data: {chunk_json}\n\n"
                chunk_count += 1
                if not first_chunk_sent:
                    first_chunk_sent = True
                    logger.info(f"📡 First content chunk sent (chunk {chunk_count}/{len(response_text) // chunk_size + 1})")
                await asyncio.sleep(0.05)  # Small delay for streaming effect
            logger.info(f"✅ Streamed {chunk_count} content chunks successfully")
        except asyncio.CancelledError:
            logger.error(f"❌ Streaming cancelled after sending {chunk_count} chunks")
            yield f"data: {json.dumps({'type': 'error', 'error': 'Request cancelled', 'message': 'The stream was cancelled before completion.'})}\n\n"
            return
        except Exception as e:
            logger.error(f"❌ Error while streaming response chunks (sent {chunk_count} chunks): {e}", exc_info=True)
            yield f"data: {json.dumps({'type': 'error', 'error': str(e), 'message': 'Error occurred while streaming response'})}\n\n"
            return
        
        logger.info("✅ Completed streaming all content chunks")
        
        # Send completion message
        logger.info("📤 Sending completion message...")
        try:
            yield f"data: {json.dumps({'type': 'complete', 'message': 'Response completed', 'conversation_id': agent_response.conversation_id})}\n\n"
            logger.info("✅ Completion message sent")
        except Exception as e:
            logger.error(f"❌ Error sending completion message: {e}", exc_info=True)
        
        # Store AI response in conversation history (non-blocking, don't fail if this errors)
        if agent_response.conversation_id:
            try:
                logger.info(f"💾 Storing AI response in conversation {agent_response.conversation_id}...")
                await conversation_service.add_message(
                    conversation_id=agent_response.conversation_id,
                    user_id=user_id,
                    role="assistant",
                    content=agent_response.response,
                    metadata={
                        "source": agent_response.source,
                        "model": "gpt-4o",
                        "usage": agent_response.usage
                    }
                )
                logger.info(f"✅ Stored AI response in conversation {agent_response.conversation_id}")
            except Exception as e:
                logger.error(f"❌ Failed to store AI response: {e}", exc_info=True)
                # Don't fail the stream if storage fails
        
        logger.info("✅ Streaming response function completed successfully")
        
    except asyncio.CancelledError:
        logger.warning("⚠️ Streaming generator cancelled by client")
        # Let the background task finish so we can persist the response even if client drops
        if task:
            try:
                agent_response: ChatResponse = await asyncio.shield(task)
                # Persist assistant message even though client disconnected
                if agent_response.conversation_id and agent_response.response:
                    try:
                        await conversation_service.add_message(
                            conversation_id=agent_response.conversation_id,
                            user_id=user_id,
                            role="assistant",
                            content=agent_response.response,
                            metadata={
                                "source": agent_response.source,
                                "model": "gpt-4o",
                                "usage": agent_response.usage
                            }
                        )
                        logger.info(f"✅ Stored AI response after client disconnect (conversation {agent_response.conversation_id})")
                    except Exception as store_err:
                        logger.error(f"❌ Failed to store AI response post-disconnect: {store_err}", exc_info=True)
            except Exception as shield_err:
                logger.error(f"❌ Background task failed post-disconnect: {shield_err}", exc_info=True)
        # Do not re-raise to avoid server-side error logs; just stop gracefully
    except Exception as e:
        logger.error(f"❌ Streaming error: {e}", exc_info=True)
        yield f"data: {json.dumps({'type': 'error', 'error': str(e), 'message': 'Sorry, I encountered an error processing your request.'})}\n\n"
    finally:
        if task and not task.done():
            try:
                task.cancel()
            except Exception:
                pass

@app.post("/chat")
async def chat_endpoint(
    # JSON request support
    query: Optional[str] = Form(None),
    user_id: Optional[str] = Form(None),
    conversation_id: Optional[str] = Form(None),
    user_context: Optional[str] = Form(None),  # JSON string for user context
    # Optional file upload
    file: Optional[UploadFile] = File(None),
):
    """
    Unified streaming chat endpoint with optional file upload support
    
    Usage:
    1. JSON: POST /chat with ChatRequest body
    2. Form: POST /chat with form fields (query, user_id, optional file)
    
    Returns:
        StreamingResponse with real-time chat response
    """
    try:
        # Form request (with optional file)
        if not query or not user_id:
            raise HTTPException(
                status_code=400,
                detail="query and user_id are required for form requests"
            )
            
        final_query = query
        final_user_id = user_id
        final_conversation_id = conversation_id
            
        # Process file if provided
        file_data = None
        if file and file.filename:
            file_content = await file.read()
            file_data = file_extractor.extract_text(file.filename, file_content)
                
            if not file_data["success"]:
                logger.error(f"❌ [CHAT] File processing failed: {file_data['error']}")
                # Continue without file, but could return error if needed
                file_data = None
        
        # Create or get conversation
        if not final_conversation_id:
            title = final_query[:50] + "..." if len(final_query) > 50 else final_query
            if file_data and file_data.get("success"):
                title += f" (+ {file_data['filename']})"
            
            conversation = await conversation_service.create_conversation(
                user_id=final_user_id,
                title=title
            )
            if conversation:
                final_conversation_id = conversation.id
                logger.info(f"✅ Created new conversation: {final_conversation_id}")
        else:
            # Check if conversation exists, if not create it with the provided ID
            logger.info(f"🔍 Checking if conversation exists: {final_conversation_id} for user: {final_user_id}")
            existing_conversation = await conversation_service.get_conversation(final_conversation_id, final_user_id)
            if not existing_conversation:
                logger.info(f"📝 Conversation not found, creating new one with ID: {final_conversation_id}")
                title = final_query[:50] + "..." if len(final_query) > 50 else final_query
                if file_data and file_data.get("success"):
                    title += f" (+ {file_data['filename']})"
                
                conversation = await conversation_service.create_conversation(
                    user_id=final_user_id,
                    title=title,
                    conversation_id=final_conversation_id
                )
                if conversation:
                    logger.info(f"✅ Created conversation with provided ID: {final_conversation_id}")
                else:
                    logger.warning(f"⚠️ Failed to create conversation with ID: {final_conversation_id}")
            else:
                logger.info(f"✅ Found existing conversation: {final_conversation_id}")
        
        # Store user message
        if final_conversation_id:
            metadata = {}
            if file_data and file_data.get("success"):
                metadata = {
                    "file_attached": True,
                    "filename": file_data["filename"],
                    "file_size": file_data["file_size"],
                    "word_count": file_data["word_count"]
                }
            
            await conversation_service.add_message(
                conversation_id=final_conversation_id,
                user_id=final_user_id,
                role="user",
                content=final_query,
                metadata=metadata
            )
        
        # Parse user context if provided
        parsed_user_context = None
        if user_context:
            try:
                parsed_user_context = json.loads(user_context)
            except json.JSONDecodeError:
                logger.warning(f"⚠️ Invalid user_context JSON: {user_context}")
        
        # Stream as Server-Sent Events (SSE). Use explicit event-stream media type and disable buffering.
        return StreamingResponse(
            stream_chat_response(final_query, final_conversation_id, final_user_id, file_data, parsed_user_context),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache, no-transform",
                "Connection": "keep-alive",
                "Content-Type": "text/event-stream; charset=utf-8",
                "X-Accel-Buffering": "no",  # Prevent proxy buffering (e.g., nginx)
                "Content-Encoding": "identity"  # Ensure no compression that might buffer
            }
        )
    except Exception as e:
        logger.error(f"❌ Chat endpoint error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/chat/sync", response_model=ChatResponseAPI)
async def chat_sync_endpoint(
    # Form support
    query: Optional[str] = Form(None),
    user_id: Optional[str] = Form(None),
    conversation_id: Optional[str] = Form(None),
    user_context: Optional[str] = Form(None),  # JSON string for user context
    file: Optional[UploadFile] = File(None),
    # JSON support
    request: Optional[ChatRequest] = None
):
    """
    Non-streaming chat endpoint (for backward compatibility)
    
    Args:
        request: ChatRequest with user query and optional context
        
    Returns:
        ChatResponseAPI with agent response
    """
    try:
        # Handle input methods
        if request:
            final_query = request.query
            final_user_id = request.user_id
            final_conversation_id = request.conversation_id
            file_data = None
        else:
            if not query or not user_id:
                raise HTTPException(status_code=400, detail="query and user_id required")
            
            final_query = query
            final_user_id = user_id
            final_conversation_id = conversation_id
            
            # Process file if provided
            file_data = None
            if file and file.filename:
                file_content = await file.read()
                file_data = file_extractor.extract_text(file.filename, file_content)
                
                if not file_data["success"]:
                    return ChatResponseAPI(
                        success=False,
                        response=f"File processing failed: {file_data['error']}",
                        source="error",
                        error=file_data["error"],
                        file_info=file_data,
                        patent_ids=[]
                    )
        
        logger.info(f"📝 Processing sync chat request: {final_query[:100]}...")
        
        # Parse user context if provided
        parsed_user_context = None
        if request and request.user_context:
            parsed_user_context = request.user_context
        elif user_context:
            try:
                parsed_user_context = json.loads(user_context)
            except json.JSONDecodeError:
                logger.warning(f"⚠️ Invalid user_context JSON: {user_context}")
        
        # Combine query with file data if available
        processed_query = final_query
        if file_data and file_data.get("success"):
            processed_query = create_combined_query(final_query, file_data)
        
        # Create or get conversation
        if not final_conversation_id:
            title = final_query[:50] + "..." if len(final_query) > 50 else final_query
            if file_data and file_data.get("success"):
                title += f" (+ {file_data['filename']})"
            
            conversation = await conversation_service.create_conversation(
                user_id=final_user_id,
                title=title
            )
            if conversation:
                final_conversation_id = conversation.id
                logger.info(f"✅ Created new conversation: {final_conversation_id}")
        else:
            # Check if conversation exists, if not create it with the provided ID
            logger.info(f"🔍 Checking if conversation exists: {final_conversation_id} for user: {final_user_id}")
            existing_conversation = await conversation_service.get_conversation(final_conversation_id, final_user_id)
            if not existing_conversation:
                logger.info(f"📝 Conversation not found, creating new one with ID: {final_conversation_id}")
                title = final_query[:50] + "..." if len(final_query) > 50 else final_query
                if file_data and file_data.get("success"):
                    title += f" (+ {file_data['filename']})"
                
                conversation = await conversation_service.create_conversation(
                    user_id=final_user_id,
                    title=title,
                    conversation_id=final_conversation_id
                )
                if conversation:
                    logger.info(f"✅ Created conversation with provided ID: {final_conversation_id}")
                else:
                    logger.warning(f"⚠️ Failed to create conversation with ID: {final_conversation_id}")
            else:
                logger.info(f"✅ Found existing conversation: {final_conversation_id}")

        # Load conversation history explicitly like the example
        conversation_history = []
        if final_conversation_id and final_user_id:
            try:
                messages = await conversation_service.get_conversation_messages(
                    conversation_id=final_conversation_id,
                    user_id=final_user_id,
                    limit=10  # Get last 10 messages for context
                )
                # Convert messages to history format that agent can understand
                for msg in messages:
                    role = "user" if msg.role == "user" else "assistant"
                    conversation_history.append({
                        "role": role,
                        "content": msg.content,
                        "timestamp": msg.created_at.isoformat() if hasattr(msg, 'created_at') else None
                    })
                logger.info(f"📚 Loaded {len(conversation_history)} messages for context")
            except Exception as e:
                logger.warning(f"⚠️ Could not load conversation history: {e}")
        
        # Process the query using the intelligent agent with explicit context
        agent_response: ChatResponse = await process_chat_query(
            processed_query, 
            user_id=final_user_id, 
            conversation_id=final_conversation_id,
            message_history=conversation_history,
            user_context=parsed_user_context
        )
        
        # Store user message
        if final_conversation_id:
            metadata = {}
            if file_data and file_data.get("success"):
                metadata = {
                    "file_attached": True,
                    "filename": file_data["filename"],
                    "file_size": file_data["file_size"],
                    "word_count": file_data["word_count"]
                }
            
            await conversation_service.add_message(
                conversation_id=final_conversation_id,
                user_id=final_user_id,
                role="user",
                content=final_query,
                metadata=metadata
            )
        
        # Store AI response
        if final_conversation_id:
            try:
                await conversation_service.add_message(
                    conversation_id=final_conversation_id,
                    user_id=final_user_id,
                    role="assistant",
                    content=agent_response.response,
                    metadata={
                        "source": agent_response.source,
                        "model": "gpt-4o",
                        "usage": agent_response.usage
                    }
                )
                logger.info(f"✅ Stored AI response in conversation {final_conversation_id}")
            except Exception as e:
                logger.error(f"❌ Failed to store AI response: {e}")
        
        return ChatResponseAPI(
            success=True,
            response=agent_response.response,
            source=agent_response.source,
            conversation_id=final_conversation_id,
            context=agent_response.context,
            file_info=file_data if file_data and file_data.get("success") else None,
            patent_ids=agent_response.patent_ids,
            patent_titles=agent_response.patent_titles
        )
        
    except Exception as e:
        logger.error(f"❌ Chat endpoint error: {e}")
        return ChatResponseAPI(
            success=False,
            response="I apologize, but I encountered an error processing your request.",
            source="error",
            error=str(e),
            patent_ids=[],
            patent_titles=[]
        )

# Conversation Management Endpoints
@app.get("/conversations/{user_id}")
async def get_user_conversations(user_id: str, limit: int = 20, offset: int = 0):
    """Get all conversations for a user"""
    try:
        conversations = await conversation_service.get_user_conversations(user_id, limit, offset)
        return {
            "success": True,
            "data": conversations,
            "pagination": {
                "limit": limit,
                "offset": offset,
                "total": len(conversations)
            }
        }
    except Exception as e:
        logger.error(f"❌ Failed to get conversations: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/conversations/{conversation_id}/messages/{user_id}")
async def get_conversation_messages(conversation_id: str, user_id: str, limit: int = 50, offset: int = 0):
    """Get messages for a specific conversation"""
    try:
        messages = await conversation_service.get_conversation_messages(conversation_id, user_id, limit, offset)
        return {
            "success": True,
            "data": messages,
            "pagination": {
                "limit": limit,
                "offset": offset,
                "total": len(messages)
            }
        }
    except Exception as e:
        logger.error(f"❌ Failed to get messages: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.put("/conversations/{conversation_id}")
async def update_conversation(conversation_id: str, user_id: str, updates: Dict[str, Any]):
    """Update conversation title or summary"""
    try:
        conversation = await conversation_service.update_conversation(conversation_id, user_id, updates)
        if conversation:
            return {"success": True, "data": conversation}
        else:
            raise HTTPException(status_code=404, detail="Conversation not found")
    except Exception as e:
        logger.error(f"❌ Failed to update conversation: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.delete("/conversations/{conversation_id}")
async def archive_conversation(conversation_id: str, user_id: str):
    """Archive a conversation"""
    try:
        success = await conversation_service.archive_conversation(conversation_id, user_id)
        if success:
            return {"success": True, "message": "Conversation archived successfully"}
        else:
            raise HTTPException(status_code=404, detail="Conversation not found")
    except Exception as e:
        logger.error(f"❌ Failed to archive conversation: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/conversations/{user_id}/stats")
async def get_user_stats(user_id: str):
    """Get conversation statistics for a user"""
    try:
        stats = await conversation_service.get_user_stats(user_id)
        return {"success": True, "data": stats}
    except Exception as e:
        logger.error(f"❌ Failed to get user stats: {e}")
        raise HTTPException(status_code=500, detail=str(e))

# Example usage endpoint for testing
@app.post("/test")
async def test_endpoint():
    """Test endpoint to verify the agent is working"""
    test_queries = [
        "machine learning in healthcare",
        "renewable energy technologies"
    ]
    
    results = []
    
    for query in test_queries:
        try:
            response = await process_chat_query(query)
            results.append({
                "query": query,
                "response": response.response[:200] + "..." if len(response.response) > 200 else response.response,
                "source": response.source,
                "success": True
            })
        except Exception as e:
            results.append({
                "query": query,
                "error": str(e),
                "success": False
            })
    
    return {
        "test_results": results,
        "message": "Agent test completed"
    }

@app.post("/pipeline/index-ip/{ip_id}")
async def index_single_ip(ip_id: str):
    """
    Index a single IP document into ChromaDB by running the ScienceBridge pipeline steps for that IP only.
    - Connects to MongoDB and fetches the document by _id
    - Filters/aggregates text, chunks it, and generates embeddings
    - Writes chunks + embeddings + metadata to ChromaDB collection 'technology_opportunities'
    - Does NOT perform any test searches
    """ 
    collection_name = "technology_opportunities"

    # Initialize components
    text_processor = EnhancedTextProcessor(embedding_model="sentence-transformers/all-MiniLM-L6-v2")
    chroma_manager = ChromaDBManager()
    chroma_ops = ChromaDBOperations(chroma_manager)
    mongo_processor = MongoDBProcessor()

    logger.info(f"🚀 Starting single-IP indexing for ip_id={ip_id}")

    # Connect to MongoDB
    if not mongo_processor.connect():
        raise HTTPException(status_code=500, detail="Failed to connect to MongoDB")

    try:
        # Fetch the document by _id (try ObjectId, then string fallback)
        doc = None
        if ObjectId is not None:
            try:
                oid = ObjectId(ip_id)
                doc = mongo_processor.collection.find_one({"_id": oid})  # type: ignore[attr-defined]
            except Exception:
                doc = None
        if doc is None:
            # Fallback to string id match
            try:
                doc = mongo_processor.collection.find_one({"_id": ip_id})  # type: ignore[attr-defined]
            except Exception:
                doc = None

        if not doc:
            raise HTTPException(status_code=404, detail=f"IP with id '{ip_id}' not found")

        # Process document with embeddings (mirrors ScienceBridgePipeline.process_mongodb_data steps)
        chunks, embeddings, metadata = text_processor.process_document_with_embeddings(doc)
        if not chunks or not embeddings:
            raise HTTPException(status_code=400, detail="No content available to index for this IP")

        # Store in ChromaDB
        chroma_ops.add_documents(
            collection_name=collection_name,
            documents=chunks,
            metadatas=metadata,
            embeddings=embeddings,
        )

        logger.info(
            f"✅ Indexed IP {ip_id}: {len(chunks)} chunks stored in collection '{collection_name}'"
        )
        return {
            "success": True,
            "chunks_indexed": len(chunks),
            "message": "IP indexed into ChromaDB successfully",
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Single-IP indexing failed for {ip_id}: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to index IP '{ip_id}': {str(e)}")
    finally:
        # Cleanup resources
        try:
            mongo_processor.close()
        finally:
            chroma_manager.close()

@app.post("/pipeline/clear-and-rerun")
async def clear_and_rerun_pipeline(limit: int = 100, batch_size: int = 5000, embedding_model: Optional[str] = None):
    """
    Clear ChromaDB and rerun the full ScienceBridge indexing pipeline.
    - Clears all Chroma collections
    - Processes MongoDB documents and re-populates Chroma with fresh embeddings
    """
    try:
        logger.warning("🚨 Pipeline clear-and-rerun requested")

        # 1) Clear ChromaDB
        chroma_manager = ChromaDBManager()
        try:
            collections_before = chroma_manager.list_collections()
            collection_names = [col.name for col in collections_before] if collections_before else []
            logger.info(f"📋 Clearing collections: {collection_names}")
            if not chroma_manager.reset_database():
                raise HTTPException(status_code=500, detail="Failed to clear ChromaDB database")
            logger.info("✅ ChromaDB cleared successfully")
        finally:
            try:
                chroma_manager.close()
            except Exception:
                pass

        # 2) Rerun pipeline
        pipeline = ScienceBridgePipeline(embedding_model=embedding_model or "sentence-transformers/all-MiniLM-L6-v2")
        logger.info(f"🚀 Rerunning pipeline with limit={limit}, batch_size={batch_size}")
        success = pipeline.process_mongodb_data(limit=limit, batch_size=batch_size)

        if not success:
            raise HTTPException(status_code=500, detail="Pipeline run failed")

        return {
            "success": True,
            "message": "ChromaDB cleared and pipeline reindexed successfully",
            "limit": limit,
            "batch_size": batch_size,
            "embedding_model": embedding_model or "sentence-transformers/all-MiniLM-L6-v2"
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Clear-and-rerun pipeline failed: {e}")
        raise HTTPException(status_code=500, detail=f"Clear-and-rerun pipeline failed: {str(e)}")

@app.post("/chromadb/clear")
async def api_clear_chromadb():
    """
    Clear all records from ChromaDB by deleting each collection.
    This reduces DB size on the server as collections are dropped.
    """
    try:
        chroma_manager = ChromaDBManager()
        collections = chroma_manager.list_collections()
        names = [c.name for c in collections] if collections else []
        deleted = []
        for name in names:
            try:
                chroma_manager.delete_collection(name)
                deleted.append(name)
            except Exception as e:
                logger.error(f"❌ Failed to delete collection '{name}': {e}")
                raise HTTPException(status_code=500, detail=f"Failed to delete collection '{name}': {str(e)}")
        return {
            "success": True,
            "message": "ChromaDB collections deleted",
            "collections_deleted": deleted,
            "total_deleted": len(deleted)
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Error clearing ChromaDB: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to clear ChromaDB: {str(e)}")
    finally:
        try:
            chroma_manager.close()
        except Exception:
            pass

def _run_vectorization_job(job_id: str, limit: int, batch_size: int, embedding_model: Optional[str], sort_by_date: bool, ascending: bool):
    """Blocking vectorization job - run in background thread"""
    import time
    # Compute effective values
    effective_limit = 0 if (limit is None) else limit  # 0 means process all
    effective_batch_size = batch_size
    _VECTORIZE_JOBS[job_id] = {
        "status": "running",
        "started_at": time.time(),
        "params": {
            "limit": effective_limit,
            "batch_size": effective_batch_size,
            "embedding_model": embedding_model or "sentence-transformers/all-MiniLM-L6-v2",
            "sort_by_date": sort_by_date,
            "ascending": ascending,
        }
    }
    try:
        pipeline = ScienceBridgePipeline(embedding_model=embedding_model or "sentence-transformers/all-MiniLM-L6-v2")
        success = pipeline.process_mongodb_data(limit=effective_limit, batch_size=effective_batch_size, sort_by_date=sort_by_date, ascending=ascending)
        _VECTORIZE_JOBS[job_id]["status"] = "completed" if success else "failed"
        _VECTORIZE_JOBS[job_id]["success"] = success
    except Exception as e:
        _VECTORIZE_JOBS[job_id]["status"] = "failed"
        _VECTORIZE_JOBS[job_id]["error"] = str(e)
    finally:
        _VECTORIZE_JOBS[job_id]["finished_at"] = time.time()

@app.post("/pipeline/vectorize")
async def start_vectorization_job(limit: Optional[int] = None, batch_size: int = 1000, embedding_model: Optional[str] = None, sort_by_date: bool = True, ascending: bool = False):
    """
    Start a non-blocking vectorization job.
    - sort_by_date: True processes documents ordered by details.normalized_date
    - ascending: False to process newest first (default)
    - limit: Optional; when not provided (None), processes all documents
    - batch_size: Default 1000
    Returns a job_id for status polling.
    """
    try:
        import uuid, threading
        job_id = str(uuid.uuid4())
        t = threading.Thread(
            target=_run_vectorization_job,
            args=(job_id, limit, batch_size, embedding_model, sort_by_date, ascending),
            daemon=True
        )
        t.start()
        return {
            "success": True,
            "job_id": job_id,
            "message": "Vectorization started in background"
        }
    except Exception as e:
        logger.error(f"❌ Failed to start vectorization job: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to start vectorization job: {str(e)}")

@app.get("/pipeline/vectorize/status/{job_id}")
async def get_vectorization_status(job_id: str):
    """
    Get the status of a vectorization job.
    """
    job = _VECTORIZE_JOBS.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return {
        "success": True,
        "job_id": job_id,
        "status": job.get("status"),
        "started_at": job.get("started_at"),
        "finished_at": job.get("finished_at"),
        "params": job.get("params"),
        "error": job.get("error"),
        "result": {"success": job.get("success")} if "success" in job else None
    }

@app.get("/chromadb/chunks")
async def get_all_chunks(
    limit: Optional[int] = None,
    offset: int = 0,
    search: Optional[str] = None,
    ip_id: Optional[str] = None
):
    """
    Get all chunks stored in ChromaDB with optional filtering
    
    Args:
        limit: Maximum number of chunks to return (default: all)
        offset: Number of chunks to skip (default: 0)
        search: Search term to filter chunks by content
        ip_id: Filter by specific IP document ID
    """
    collection_name = "technology_opportunities"
    
    try:
        chroma_manager = ChromaDBManager()
        collection = chroma_manager.get_collection(collection_name)
        
        # Get collection info
        total_count = collection.count()
        
        # Build where filter if ip_id provided
        where_filter = None
        if ip_id:
            where_filter = {"ip_id": ip_id}
        
        # Get all documents from the collection 
        if search:
            # Perform similarity search if search term provided
            results = collection.query(
                query_texts=[search],
                n_results=limit or 100,
                where=where_filter,
                include=["documents", "metadatas", "distances"]
            )
            
            chunks = []
            for i in range(len(results["documents"][0])):
                chunks.append({
                    "id": results["ids"][0][i] if "ids" in results else None,
                    "content": results["documents"][0][i],
                    "metadata": results["metadatas"][0][i] if results["metadatas"] else {},
                    "distance": results["distances"][0][i] if "distances" in results else None
                })
        else:
            # Get all documents (ChromaDB's get() has a default limit, so we need to handle this)
            # If no limit specified, get all by using the total count
            actual_limit = limit if limit is not None else total_count
            
            all_results = collection.get(
                where=where_filter,
                limit=actual_limit,
                offset=offset,
                include=["documents", "metadatas"]
            )
            
            chunks = []
            for i in range(len(all_results["documents"])):
                chunks.append({
                    "id": all_results["ids"][i],
                    "content": all_results["documents"][i],
                    "metadata": all_results["metadatas"][i] if all_results["metadatas"] else {}
                })
        
        return {
            "success": True,
            "total_chunks": total_count,
            "returned_chunks": len(chunks),
            "offset": offset,
            "chunks": chunks,
            "collection": collection_name
        }
        
    except Exception as e:
        logger.error(f"Error retrieving chunks: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to retrieve chunks: {str(e)}")
    finally:
        try:
            chroma_manager.close()
        except:
            pass

@app.get("/chromadb/ips")
async def get_all_ips():
    """
    Get a list of all IPs (intellectual properties) in ChromaDB
    Returns IP IDs, titles, universities, and chunk counts
    """
    collection_name = "technology_opportunities"
    
    try:
        chroma_manager = ChromaDBManager()
        collection = chroma_manager.get_collection(collection_name)
        
        # Get all documents with metadata
        all_results = collection.get(
            include=["metadatas"]
        )
        
        # Group by IP ID
        ips_dict = {}
        for metadata in all_results["metadatas"]:
            if metadata and "ip_id" in metadata:
                ip_id = metadata["ip_id"]
                if ip_id not in ips_dict:
                    ips_dict[ip_id] = {
                        "ip_id": ip_id,
                        "ip_title": metadata.get("ip_title", "Unknown"),
                        "university": metadata.get("university", "Unknown"),
                        "chunk_count": 0,
                        "therapeutic_modalities": metadata.get("therapeutic_modalities", ""),
                        "researchers": metadata.get("researchers", ""),
                        "licensing_intent": metadata.get("licensing_intent", ""),
                        # Expose normalized publication/post date if present in metadata
                        "published_date": metadata.get("post_date", "")
                    }
                ips_dict[ip_id]["chunk_count"] += 1
        
        # Convert to list and sort by title
        ips_list = sorted(ips_dict.values(), key=lambda x: x["ip_title"])
        
        return {
            "success": True,
            "total_ips": len(ips_list),
            "ips": ips_list
        }
        
    except Exception as e:
        logger.error(f"Error retrieving IPs: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to retrieve IPs: {str(e)}")
    finally:
        try:
            chroma_manager.close()
        except:
            pass

@app.delete("/chromadb/clear")
async def clear_chromadb():
    """
    Clear all records from ChromaDB database
    
    ⚠️ WARNING: This will delete ALL data from ChromaDB permanently!
    Use with caution - this operation cannot be undone.
    
    Returns:
        success: bool - Whether the operation was successful
        message: str - Confirmation message
        collections_cleared: list - List of collections that were cleared
    """
    try:
        logger.warning("🚨 ChromaDB clear operation initiated")
        
        chroma_manager = ChromaDBManager()
        
        # Get list of collections before clearing
        collections_before = chroma_manager.list_collections()
        collection_names = [col.name for col in collections_before] if collections_before else []
        
        logger.info(f"📋 Collections to clear: {collection_names}")
        
        # Reset the entire database
        reset_success = chroma_manager.reset_database()
        
        if reset_success:
            logger.info(f"✅ ChromaDB cleared successfully - {len(collection_names)} collections deleted")
            return {
                "success": True,
                "message": f"ChromaDB database cleared successfully. All data has been permanently deleted.",
                "collections_cleared": collection_names,
                "total_collections_cleared": len(collection_names)
            }
        else:
            logger.error("❌ ChromaDB clear operation failed")
            raise HTTPException(status_code=500, detail="Failed to clear ChromaDB database")
        
    except Exception as e:
        logger.error(f"❌ Error clearing ChromaDB: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to clear ChromaDB: {str(e)}")
    finally:
        try:
            chroma_manager.close()
        except:
            pass

@app.get("/chromadb/chunks/viewer", response_class=HTMLResponse)
async def chunks_viewer():
    """
    HTML interface to view and search ChromaDB chunks
    """
    html_content = """
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>ChromaDB Chunks Viewer</title>
        <style>
            * {
                margin: 0;
                padding: 0;
                box-sizing: border-box;
            }
            
            body {
                font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Oxygen, Ubuntu, Cantarell, sans-serif;
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                min-height: 100vh;
                padding: 20px;
            }
            
            .container {
                max-width: 1400px;
                margin: 0 auto;
                background: white;
                border-radius: 20px;
                box-shadow: 0 20px 60px rgba(0,0,0,0.3);
                overflow: hidden;
            }
            
            .header {
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                color: white;
                padding: 30px;
                text-align: center;
            }
            
            .header h1 {
                font-size: 32px;
                margin-bottom: 10px;
            }
            
            .header p {
                opacity: 0.9;
                font-size: 16px;
            }
            
            .controls {
                padding: 20px 30px;
                background: #f8f9fa;
                border-bottom: 2px solid #e9ecef;
                display: flex;
                gap: 15px;
                flex-wrap: wrap;
                align-items: center;
            }
            
            .search-box {
                flex: 1;
                min-width: 250px;
            }
            
            .search-box input {
                width: 100%;
                padding: 12px 20px;
                border: 2px solid #dee2e6;
                border-radius: 10px;
                font-size: 15px;
                transition: all 0.3s;
            }
            
            .search-box input:focus {
                outline: none;
                border-color: #667eea;
                box-shadow: 0 0 0 3px rgba(102, 126, 234, 0.1);
            }
            
            .filter-box {
                display: flex;
                gap: 10px;
                align-items: center;
            }
            
            .filter-box input {
                padding: 12px 15px;
                border: 2px solid #dee2e6;
                border-radius: 10px;
                font-size: 14px;
                width: 200px;
            }
            
            button {
                padding: 12px 25px;
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                color: white;
                border: none;
                border-radius: 10px;
                font-size: 15px;
                font-weight: 600;
                cursor: pointer;
                transition: transform 0.2s, box-shadow 0.2s;
            }
            
            button:hover {
                transform: translateY(-2px);
                box-shadow: 0 5px 15px rgba(102, 126, 234, 0.4);
            }
            
            button:active {
                transform: translateY(0);
            }
            
            .stats {
                padding: 20px 30px;
                background: #e7f3ff;
                border-bottom: 2px solid #bee5eb;
                display: flex;
                gap: 30px;
                flex-wrap: wrap;
            }
            
            .stat-item {
                display: flex;
                flex-direction: column;
            }
            
            .stat-label {
                font-size: 12px;
                color: #6c757d;
                text-transform: uppercase;
                font-weight: 600;
                margin-bottom: 5px;
            }
            
            .stat-value {
                font-size: 24px;
                font-weight: 700;
                color: #667eea;
            }
            
            .chunks-container {
                padding: 20px 30px;
                max-height: calc(100vh - 400px);
                overflow-y: auto;
            }
            
            .chunk-card {
                background: white;
                border: 2px solid #e9ecef;
                border-radius: 12px;
                padding: 20px;
                margin-bottom: 15px;
                transition: all 0.3s;
            }
            
            .chunk-card:hover {
                border-color: #667eea;
                box-shadow: 0 5px 15px rgba(102, 126, 234, 0.1);
                transform: translateY(-2px);
            }
            
            .chunk-header {
                display: flex;
                justify-content: space-between;
                align-items: start;
                margin-bottom: 15px;
                gap: 15px;
            }
            
            .chunk-id {
                font-size: 11px;
                color: #6c757d;
                font-family: 'Courier New', monospace;
                background: #f8f9fa;
                padding: 5px 10px;
                border-radius: 5px;
                flex-shrink: 0;
            }
            
            .chunk-metadata {
                display: flex;
                gap: 10px;
                flex-wrap: wrap;
                flex: 1;
            }
            
            .meta-tag {
                font-size: 11px;
                padding: 4px 10px;
                border-radius: 15px;
                background: #e7f3ff;
                color: #0056b3;
                font-weight: 600;
            }
            
            .chunk-content {
                line-height: 1.8;
                color: #212529;
                background: #f8f9fa;
                padding: 15px;
                border-radius: 8px;
                border-left: 4px solid #667eea;
                white-space: pre-wrap;
                word-wrap: break-word;
            }
            
            .distance-badge {
                background: #ffc107;
                color: #000;
                padding: 5px 10px;
                border-radius: 15px;
                font-size: 12px;
                font-weight: 600;
            }
            
            .loading {
                text-align: center;
                padding: 40px;
                color: #6c757d;
                font-size: 18px;
            }
            
            .error {
                background: #f8d7da;
                color: #721c24;
                padding: 20px;
                margin: 20px 30px;
                border-radius: 10px;
                border-left: 4px solid #dc3545;
            }
            
            .no-results {
                text-align: center;
                padding: 60px 20px;
                color: #6c757d;
            }
            
            .no-results-icon {
                font-size: 64px;
                margin-bottom: 20px;
                opacity: 0.3;
            }
            
            @keyframes spin {
                0% { transform: rotate(0deg); }
                100% { transform: rotate(360deg); }
            }
            
            .spinner {
                border: 3px solid #f3f3f3;
                border-top: 3px solid #667eea;
                border-radius: 50%;
                width: 40px;
                height: 40px;
                animation: spin 1s linear infinite;
                margin: 20px auto;
            }
        </style>
    </head>
    <body>
        <div class="container">
            <div class="header">
                <h1>🔍 ChromaDB Chunks Viewer</h1>
                <p>Explore and search through your RAG vector database</p>
            </div>
            
            <div class="controls">
                <div class="search-box">
                    <input 
                        type="text" 
                        id="searchInput" 
                        placeholder="🔎 Search chunks by content (semantic search)..."
                    >
                </div>
                <div class="filter-box">
                    <select id="ipSelector" style="padding: 12px 15px; border: 2px solid #dee2e6; border-radius: 10px; font-size: 14px; min-width: 300px; background: white;">
                        <option value="">All IPs (loading...)</option>
                    </select>
                    <input 
                        type="number" 
                        id="limitInput" 
                        placeholder="Limit (default: all)"
                        min="1"
                        max="100000"
                        title="Leave empty to load all chunks"
                    >
                    <label style="display: flex; align-items: center; gap: 8px; font-size: 14px; cursor: pointer;">
                        <input type="checkbox" id="groupByIp" checked style="width: 18px; height: 18px; cursor: pointer;">
                        <span>Group by IP</span>
                    </label>
                </div>
                <button onclick="loadChunks()">🔄 Load Chunks</button>
                <button onclick="clearFilters()">✖ Clear</button>
            </div>
            
            <div class="stats" id="statsContainer" style="display: none;">
                <div class="stat-item">
                    <span class="stat-label">Total Chunks in DB</span>
                    <span class="stat-value" id="totalChunks">0</span>
                </div>
                <div class="stat-item">
                    <span class="stat-label">Displayed on Page</span>
                    <span class="stat-value" id="displayedChunks">0</span>
                </div>
                <div class="stat-item">
                    <span class="stat-label">Collection</span>
                    <span class="stat-value" style="font-size: 16px;" id="collectionName">-</span>
                </div>
            </div>
            
            <div class="chunks-container" id="chunksContainer">
                <div class="no-results">
                    <div class="no-results-icon">📦</div>
                    <h2>No chunks loaded</h2>
                    <p>Click "Load Chunks" to view the database contents</p>
                </div>
            </div>
        </div>
        
        <script>
            let currentData = null;
            let allIps = [];
            
            // Load IPs on page load
            async function loadIps() {
                try {
                    const response = await fetch('/chromadb/ips');
                    const data = await response.json();
                    
                    if (data.success) {
                        allIps = data.ips;
                        const selector = document.getElementById('ipSelector');
                        selector.innerHTML = '<option value="">📚 All IPs (' + data.total_ips + ' total)</option>';
                        
                        data.ips.forEach(ip => {
                            const option = document.createElement('option');
                            option.value = ip.ip_id;
                            option.textContent = `${ip.ip_title} (${ip.chunk_count} chunks) - ${ip.university}`;
                            selector.appendChild(option);
                        });
                    }
                } catch (error) {
                    console.error('Failed to load IPs:', error);
                }
            }
            
            async function loadChunks() {
                const searchTerm = document.getElementById('searchInput').value.trim();
                const selectedIpId = document.getElementById('ipSelector').value;
                const limit = document.getElementById('limitInput').value.trim();
                
                const container = document.getElementById('chunksContainer');
                container.innerHTML = '<div class="loading"><div class="spinner"></div><p>Loading chunks...</p></div>';
                
                // Build query parameters
                const params = new URLSearchParams();
                if (searchTerm) params.append('search', searchTerm);
                if (selectedIpId) params.append('ip_id', selectedIpId);
                if (limit) params.append('limit', limit);
                
                try {
                    const response = await fetch(`/chromadb/chunks?${params.toString()}`);
                    const data = await response.json();
                    
                    if (!data.success) {
                        throw new Error(data.error || 'Failed to load chunks');
                    }
                    
                    currentData = data;
                    displayChunks(data);
                    
                } catch (error) {
                    container.innerHTML = `
                        <div class="error">
                            <h3>❌ Error loading chunks</h3>
                            <p>${error.message}</p>
                        </div>
                    `;
                }
            }
            
            function displayChunks(data) {
                const container = document.getElementById('chunksContainer');
                const statsContainer = document.getElementById('statsContainer');
                const groupByIp = document.getElementById('groupByIp').checked;
                
                // Update stats
                document.getElementById('totalChunks').textContent = data.total_chunks.toLocaleString();
                document.getElementById('displayedChunks').textContent = data.returned_chunks.toLocaleString();
                document.getElementById('collectionName').textContent = data.collection;
                statsContainer.style.display = 'flex';
                
                // Display chunks
                if (data.chunks.length === 0) {
                    container.innerHTML = `
                        <div class="no-results">
                            <div class="no-results-icon">🔍</div>
                            <h2>No chunks found</h2>
                            <p>Try adjusting your search or filters</p>
                        </div>
                    `;
                    return;
                }
                
                if (groupByIp) {
                    // Group chunks by IP
                    const groupedChunks = {};
                    data.chunks.forEach(chunk => {
                        const ipId = chunk.metadata?.ip_id || 'unknown';
                        if (!groupedChunks[ipId]) {
                            groupedChunks[ipId] = {
                                ip_title: chunk.metadata?.ip_title || 'Unknown IP',
                                university: chunk.metadata?.university || 'Unknown',
                                chunks: []
                            };
                        }
                        groupedChunks[ipId].chunks.push(chunk);
                    });
                    
                    // Render grouped view
                    container.innerHTML = Object.entries(groupedChunks).map(([ipId, group]) => {
                        const chunksHtml = group.chunks.map((chunk, index) => renderChunk(chunk, index)).join('');
                        return `
                            <div style="margin-bottom: 30px; border: 3px solid #667eea; border-radius: 15px; overflow: hidden;">
                                <div style="background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; padding: 15px 20px;">
                                    <h3 style="margin: 0 0 5px 0; font-size: 18px;">📄 ${escapeHtml(group.ip_title)}</h3>
                                    <p style="margin: 0; opacity: 0.9; font-size: 14px;">
                                        🏛️ ${escapeHtml(group.university)} | 
                                        📦 ${group.chunks.length} chunk${group.chunks.length > 1 ? 's' : ''}
                                    </p>
                                </div>
                                <div style="padding: 10px;">
                                    ${chunksHtml}
                                </div>
                            </div>
                        `;
                    }).join('');
                } else {
                    // Flat list view
                    container.innerHTML = data.chunks.map((chunk, index) => renderChunk(chunk, index)).join('');
                }
            }
            
            function renderChunk(chunk, index) {
                const metadata = chunk.metadata || {};
                
                // Key metadata to highlight
                const keyMeta = ['ip_title', 'university', 'researchers', 'therapeutic_modalities', 'licensing_intent'];
                const keyMetaTags = keyMeta
                    .filter(key => metadata[key])
                    .map(key => {
                        const value = metadata[key];
                        const displayValue = typeof value === 'string' && value.length > 50 
                            ? value.substring(0, 50) + '...' 
                            : value;
                        return `<span class="meta-tag">${key.replace(/_/g, ' ')}: ${displayValue}</span>`;
                    })
                    .join('');
                
                // Other metadata
                const otherMetaTags = Object.entries(metadata)
                    .filter(([key]) => !keyMeta.includes(key) && !key.startsWith('_') && !['ip_id', 'chunk_index', 'chunk_type'].includes(key))
                    .map(([key, value]) => {
                        const displayValue = typeof value === 'string' && value.length > 30 
                            ? value.substring(0, 30) + '...' 
                            : value;
                        return `<span class="meta-tag" style="background: #f8f9fa; color: #6c757d;">${key}: ${displayValue}</span>`;
                    })
                    .join('');
                
                const distanceBadge = chunk.distance !== undefined && chunk.distance !== null
                    ? `<span class="distance-badge">Distance: ${chunk.distance.toFixed(4)}</span>`
                    : '';
                
                const chunkInfo = metadata.chunk_index !== undefined && metadata.total_chunks
                    ? `<span class="meta-tag" style="background: #fff3cd; color: #856404;">Chunk ${metadata.chunk_index + 1}/${metadata.total_chunks}</span>`
                    : '';
                
                return `
                    <div class="chunk-card">
                        <div class="chunk-header">
                            <div class="chunk-metadata">
                                ${chunkInfo}
                                ${keyMetaTags}
                                ${distanceBadge}
                            </div>
                            <div class="chunk-id">#${index + 1}</div>
                        </div>
                        ${otherMetaTags ? `<div style="margin-bottom: 10px;">${otherMetaTags}</div>` : ''}
                        <div class="chunk-content">${escapeHtml(chunk.content)}</div>
                    </div>
                `;
            }
            
            function clearFilters() {
                document.getElementById('searchInput').value = '';
                document.getElementById('ipSelector').value = '';
                document.getElementById('limitInput').value = '';
                document.getElementById('groupByIp').checked = true;
            }
            
            function escapeHtml(text) {
                const div = document.createElement('div');
                div.textContent = text;
                return div.innerHTML;
            }
            
            // Load chunks on Enter key
            document.getElementById('searchInput').addEventListener('keypress', (e) => {
                if (e.key === 'Enter') loadChunks();
            });
            
            document.getElementById('limitInput').addEventListener('keypress', (e) => {
                if (e.key === 'Enter') loadChunks();
            });
            
            // Auto-load when IP is selected
            document.getElementById('ipSelector').addEventListener('change', () => {
                loadChunks();
            });
            
            // Reload when grouping changes
            document.getElementById('groupByIp').addEventListener('change', () => {
                if (currentData) displayChunks(currentData);
            });
            
            // Load IPs on page load
            window.addEventListener('DOMContentLoaded', () => {
                loadIps();
            });
        </script>
    </body>
    </html>
    """
    return HTMLResponse(content=html_content)

if __name__ == "__main__":
    import uvicorn
    
    # Configure logging
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    # Run the server
    uvicorn.run(
        "chat_endpoint:app",
        host="0.0.0.0",
        port=8001,
        reload=False,
        log_level="info"
    )