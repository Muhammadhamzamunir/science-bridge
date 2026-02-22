#!/usr/bin/env python3
"""
Enhanced Text Processor with Custom Embeddings
Handles text processing, chunking, and embedding generation
"""

import logging
import re
from typing import List, Dict, Any, Optional, Tuple
from langchain_text_splitters import RecursiveCharacterTextSplitter
import numpy as np
from datetime import datetime

# Set up logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def normalize_date_to_iso(date_str: str) -> str:
    """
    Normalize various date formats to ISO format (YYYY-MM-DD)
    
    Handles formats like:
    - "Jan. 9, 2025"
    - "January 9, 2025"
    - "May. 17, 2025"
    - "2025-05-17" (already ISO)
    - "05/17/2025"
    - "17/05/2025" (day/month/year)
    
    Returns:
        ISO format date string (YYYY-MM-DD) or original string if parsing fails
    """
    if not date_str or not isinstance(date_str, str):
        return ""
    
    date_str = date_str.strip()
    
    # Already in ISO format
    if re.match(r'^\d{4}-\d{2}-\d{2}$', date_str):
        return date_str
    
    # Try various formats
    date_formats = [
        # "Jan. 9, 2025" or "January 9, 2025"
        ('%b %d, %Y', lambda s: s.replace('.', '')),  # Remove periods first, then parse
        ('%B %d, %Y', None),
        ('%b %d, %Y', None),
        
        # "9 Jan. 2025" or "9 January 2025"
        ('%d %b %Y', lambda s: s.replace('.', '').replace(',', '')),  # Remove periods and commas
        ('%d %B %Y', None),
        ('%d %b %Y', None),
        
        # "05/17/2025" (US format)
        ('%m/%d/%Y', None),
        
        # "17/05/2025" (European format)
        ('%d/%m/%Y', None),
        
        # "2025/05/17"
        ('%Y/%m/%d', None),
        
        # "May 17, 2025"
        ('%B %d, %Y', None),
    ]
    
    for date_format, preprocessor in date_formats:
        try:
            # Apply preprocessor if provided (e.g., remove periods)
            test_str = preprocessor(date_str) if preprocessor else date_str
            
            # Try to parse
            parsed_date = datetime.strptime(test_str, date_format)
            
            # Convert to ISO format
            iso_date = parsed_date.strftime('%Y-%m-%d')
            logger.debug(f"📅 Normalized date: '{date_str}' → '{iso_date}'")
            return iso_date
            
        except ValueError:
            continue
    
    # If all formats fail, log warning and return original
    logger.warning(f"⚠️ Could not normalize date format: '{date_str}' - storing as-is")
    return date_str

class EnhancedTextProcessor:
    """Enhanced text processor with custom embedding capabilities"""
    
    def __init__(self, embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"):
        self.text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=1000,
            chunk_overlap=200,
            length_function=len,
            separators=["\n\n", "\n", ". ", " ", ""]
        )
        self.embedding_model = embedding_model
        self._embedding_model = None
        # URL pattern for filtering
        self.url_pattern = re.compile(
            r'http[s]?://(?:[a-zA-Z]|[0-9]|[$-_@.&+]|[!*\\(\\),]|(?:%[0-9a-fA-F][0-9a-fA-F]))+|'
            r'www\.(?:[a-zA-Z]|[0-9]|[$-_@.&+]|[!*\\(\\),]|(?:%[0-9a-fA-F][0-9a-fA-F]))+|'
            r'(?:[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?\.)+[a-zA-Z]{2,}(?:/[^\s]*)?',
            re.IGNORECASE
        )
    
    def _load_embedding_model(self):
        """Load the embedding model"""
        try:
            from sentence_transformers import SentenceTransformer
            if self._embedding_model is None:
                logger.info(f"🔄 Loading embedding model: {self.embedding_model}")
                self._embedding_model = SentenceTransformer(self.embedding_model)
                logger.info("✅ Embedding model loaded successfully")
            return self._embedding_model
        except ImportError:
            logger.warning("⚠️  sentence-transformers not available, using fallback")
            return None
        except Exception as e:
            logger.error(f"❌ Failed to load embedding model: {e}")
            return None
    
    def filter_urls_from_text(self, text: str) -> str:
        """Remove URLs from text content"""
        if not text:
            return text
        
        # Remove URLs from text
        filtered_text = self.url_pattern.sub('', text)
        
        # Clean up extra whitespace
        filtered_text = re.sub(r'\s+', ' ', filtered_text).strip()
        
        return filtered_text
    
    def filter_urls_from_document(self, document: Dict[str, Any]) -> Dict[str, Any]:
        """Remove URL fields and URLs from text content in document"""
        # Create a copy to avoid modifying original
        filtered_doc = document.copy()
        
        # Remove URL fields from document
        url_fields = ['url', 'link', 'website', 'web_url', 'source_url', 'reference_url']
        for field in url_fields:
            if field in filtered_doc:
                del filtered_doc[field]
            if 'details' in filtered_doc and isinstance(filtered_doc['details'], dict):
                if field in filtered_doc['details']:
                    del filtered_doc['details'][field]
        
        # Filter URLs from text fields
        text_fields = ['title', 'abstract', 'summary', 'benefit', 'market_application']
        if 'details' in filtered_doc and isinstance(filtered_doc['details'], dict):
            for field in text_fields:
                if field in filtered_doc['details']:
                    if isinstance(filtered_doc['details'][field], str):
                        filtered_doc['details'][field] = self.filter_urls_from_text(filtered_doc['details'][field])
                    elif isinstance(filtered_doc['details'][field], list):
                        # Handle list fields like summary
                        filtered_list = []
                        for item in filtered_doc['details'][field]:
                            if isinstance(item, str):
                                filtered_list.append(self.filter_urls_from_text(item))
                            else:
                                filtered_list.append(item)
                        filtered_doc['details'][field] = filtered_list
        
        return filtered_doc
    
    def extract_text_content(self, document: Dict[str, Any]) -> str:
        """Extract and combine ALL text content from a document"""
        text_parts = []
        
        # Extract title
        if document.get('details', {}).get('title'):
            text_parts.append(f"Title: {document['details']['title']}")
        
        # Extract post date
        if document.get('details', {}).get('post_date'):
            text_parts.append(f"Post Date: {document['details']['post_date']}")
        
        # Extract abstract
        if document.get('details', {}).get('abstract'):
            text_parts.append(f"Abstract: {document['details']['abstract']}")
        
        # Extract summary
        if document.get('details', {}).get('summary'):
            summary_text = document['details']['summary']
            if isinstance(summary_text, list):
                summary_text = " ".join(summary_text)
            text_parts.append(f"Summary: {summary_text}")
        
        # Extract benefit
        if document.get('details', {}).get('benefit'):
            text_parts.append(f"Benefit: {document['details']['benefit']}")
        
        # Extract market application
        if document.get('details', {}).get('market_application'):
            text_parts.append(f"Market Application: {document['details']['market_application']}")
        
        # Extract technology description
        if document.get('details', {}).get('technology_description'):
            text_parts.append(f"Technology Description: {document['details']['technology_description']}")
        
        # Extract researchers/inventors
        if document.get('details', {}).get('researchers'):
            researchers = document['details']['researchers']
            if isinstance(researchers, list) and researchers:
                text_parts.append(f"Researchers/Inventors: {', '.join(researchers)}")
        
        # Extract organizations
        if document.get('details', {}).get('organizations'):
            orgs = document['details']['organizations']
            if isinstance(orgs, list) and orgs:
                org_names = []
                for org in orgs:
                    if isinstance(org, dict) and org.get('name'):
                        org_names.append(org['name'])
                    elif isinstance(org, str):
                        org_names.append(org)
                if org_names:
                    text_parts.append(f"Organizations: {', '.join(org_names)}")
        
        # Extract licensing contacts
        if document.get('details', {}).get('licensing_contacts'):
            contacts = document['details']['licensing_contacts']
            if isinstance(contacts, list) and contacts:
                contact_info = []
                for contact in contacts:
                    if isinstance(contact, dict):
                        contact_parts = []
                        if contact.get('name'):
                            contact_parts.append(f"Name: {contact['name']}")
                        if contact.get('email'):
                            contact_parts.append(f"Email: {contact['email']}")
                        if contact.get('phone'):
                            contact_parts.append(f"Phone: {contact['phone']}")
                        if contact_parts:
                            contact_info.append("; ".join(contact_parts))
                if contact_info:
                    text_parts.append(f"Licensing Contacts: {' | '.join(contact_info)}")
        
        # Extract publications
        if document.get('details', {}).get('publications'):
            pubs = document['details']['publications']
            if isinstance(pubs, dict) and pubs.get('text'):
                text_parts.append(f"Publications: {pubs['text']}")
            elif isinstance(pubs, list) and pubs:
                text_parts.append(f"Publications: {'; '.join(pubs)}")
        
        # Extract companies interested
        if document.get('details', {}).get('companies_interested'):
            companies = document['details']['companies_interested']
            if isinstance(companies, list) and companies:
                company_info = []
                for company in companies:
                    if isinstance(company, dict):
                        name = company.get('name', '')
                        match_score = company.get('match_score', '')
                        if name:
                            company_str = name
                            if match_score:
                                company_str += f" (Match Score: {match_score})"
                            company_info.append(company_str)
                    elif isinstance(company, str):
                        company_info.append(company)
                if company_info:
                    text_parts.append(f"Companies Interested: {', '.join(company_info)}")
        
        # Extract IP/Patent information from scraped_content
        if document.get('details', {}).get('scraped_content'):
            scraped = document['details']['scraped_content']
            if isinstance(scraped, dict):
                # Extract body_text from scraped content (contains patent details)
                for url_key, content in scraped.items():
                    if isinstance(content, dict):
                        body_text = content.get('body_text', '')
                        # Look for IP/Patent specific information patterns
                        if body_text and any(keyword in body_text.lower() for keyword in ['patent', 'ip date', 'application', 'filed', 'status']):
                            # Extract patent-specific sections
                            import re
                            # Try to extract patent number, date, status
                            patent_info_parts = []
                            
                            # Look for IP Date
                            date_match = re.search(r'IP Date:\s*([^\n]+)', body_text, re.IGNORECASE)
                            if date_match:
                                patent_info_parts.append(f"IP Date: {date_match.group(1).strip()}")
                            
                            # Look for Number
                            number_match = re.search(r'Number:\s*([^\n]+)', body_text, re.IGNORECASE)
                            if number_match:
                                patent_info_parts.append(f"Patent Number: {number_match.group(1).strip()}")
                            
                            # Look for Status
                            status_match = re.search(r'Status:\s*([^\n]+)', body_text, re.IGNORECASE)
                            if status_match:
                                patent_info_parts.append(f"Patent Status: {status_match.group(1).strip()}")
                            
                            if patent_info_parts:
                                text_parts.append("IP/Patent Information: " + "; ".join(patent_info_parts))
        
        # Extract additional data
        if document.get('details', {}).get('additional_data'):
            additional = document['details']['additional_data']
            if isinstance(additional, dict):
                for key, value in additional.items():
                    if isinstance(value, str) and value.strip():
                        # Filter out URLs from additional data
                        filtered_value = self.filter_urls_from_text(value)
                        if filtered_value:
                            text_parts.append(f"{key.replace('_', ' ').title()}: {filtered_value}")
        
        # Extract university name (fallback)
        if document.get('university_name'):
            text_parts.append(f"University: {document['university_name']}")
        
        # Extract classification data from processing_results stage_1
        if document.get('processing_results', {}).get('stage_1', {}).get('classification'):
            classification = document['processing_results']['stage_1']['classification']
            if classification.get('mainSector'):
                text_parts.append(f"Main Sector: {classification['mainSector']}")
            if classification.get('reasoning'):
                text_parts.append(f"Classification Reasoning: {classification['reasoning']}")
        
        # Extract comprehensive tagging data from processing_results stage_2
        if document.get('processing_results', {}).get('stage_2', {}).get('tagging'):
            tagging = document['processing_results']['stage_2']['tagging']
            
            # Extract therapeutic areas
            if tagging.get('primaryTherapeuticArea'):
                therapeutic = tagging['primaryTherapeuticArea']
                if isinstance(therapeutic, list) and therapeutic:
                    text_parts.append(f"Primary Therapeutic Area: {', '.join(therapeutic)}")
            
            # Extract therapeutic modalities
            if tagging.get('therapeuticModalities'):
                modalities = tagging['therapeuticModalities']
                if isinstance(modalities, list) and modalities:
                    text_parts.append(f"Therapeutic Modalities: {', '.join(modalities)}")
            
            # Extract device categories
            if tagging.get('deviceCategories'):
                devices = tagging['deviceCategories']
                if isinstance(devices, list) and devices:
                    text_parts.append(f"Device Categories: {', '.join(devices)}")
            
            # Extract development phase
            if tagging.get('developmentPhase'):
                phase = tagging['developmentPhase']
                if isinstance(phase, list) and phase:
                    text_parts.append(f"Development Phase: {', '.join(phase)}")
            
            # Extract IP status
            if tagging.get('ipStatus'):
                ip_status = tagging['ipStatus']
                if isinstance(ip_status, list) and ip_status:
                    text_parts.append(f"IP Status: {', '.join(ip_status)}")
            
            # Extract licensing intent
            if tagging.get('licensingIntent'):
                licensing = tagging['licensingIntent']
                if isinstance(licensing, list) and licensing:
                    text_parts.append(f"Licensing Intent: {', '.join(licensing)}")
            
            # Extract country/region
            if tagging.get('countryRegion'):
                country = tagging['countryRegion']
                if isinstance(country, list) and country:
                    text_parts.append(f"Country/Region: {', '.join(country)}")
            
            # Extract developer type
            if tagging.get('developerType'):
                dev_type = tagging['developerType']
                if isinstance(dev_type, list) and dev_type:
                    dev_info = []
                    for dev in dev_type:
                        if isinstance(dev, dict):
                            dev_str = dev.get('type', '')
                            org = dev.get('organization', '')
                            if org:
                                dev_str += f" ({org})"
                            if dev_str:
                                dev_info.append(dev_str)
                        elif isinstance(dev, str):
                            dev_info.append(dev)
                    if dev_info:
                        text_parts.append(f"Developer Type: {', '.join(dev_info)}")
            
            # Extract methodologies
            if tagging.get('methodologies'):
                methods = tagging['methodologies']
                if isinstance(methods, list) and methods:
                    text_parts.append(f"Methodologies: {', '.join(methods)}")
            
            # Extract intellectual property classification
            if tagging.get('intellectualPropertyClassification'):
                ip_class = tagging['intellectualPropertyClassification']
                if isinstance(ip_class, dict):
                    ip_parts = []
                    for key, value in ip_class.items():
                        if isinstance(value, list):
                            ip_parts.append(f"{key}: {', '.join(value)}")
                        elif isinstance(value, str):
                            ip_parts.append(f"{key}: {value}")
                    if ip_parts:
                        text_parts.append(f"Intellectual Property Classification: {'; '.join(ip_parts)}")
        
        return "\n\n".join(text_parts)
    
    def create_chunks(self, text: str) -> List[str]:
        """Split text into chunks"""
        try:
            chunks = self.text_splitter.split_text(text)
            logger.info(f"📝 Created {len(chunks)} text chunks")
            return chunks
        except Exception as e:
            logger.error(f"❌ Failed to create chunks: {e}")
            return [text]  # Return original text as single chunk
    
    def generate_embeddings(self, texts: List[str]) -> List[List[float]]:
        """Generate embeddings for a list of texts"""
        try:
            model = self._load_embedding_model()
            if model is None:
                logger.warning("⚠️  Using fallback embedding method")
                return self._fallback_embeddings(texts)
            
            logger.info(f"🔢 Generating embeddings for {len(texts)} texts...")
            embeddings = model.encode(texts, convert_to_tensor=False)
            
            # Convert to list of lists for ChromaDB compatibility
            if isinstance(embeddings, np.ndarray):
                embeddings = embeddings.tolist()
            
            logger.info("✅ Embeddings generated successfully")
            return embeddings
            
        except Exception as e:
            logger.error(f"❌ Failed to generate embeddings: {e}")
            return self._fallback_embeddings(texts)
    
    def _get_timestamp_from_date(self, date_str: str) -> Optional[int]:
        """
        Convert a date string to Unix timestamp (integer) for efficient ChromaDB filtering.
        
        Args:
            date_str: Date string in any format
            
        Returns:
            Unix timestamp as integer, or None if date cannot be parsed
        """
        if not date_str or not isinstance(date_str, str):
            return None
        
        # Normalize to ISO format first
        iso_date = normalize_date_to_iso(date_str)
        if not iso_date:
            return None
        
        try:
            # Parse ISO date and convert to timestamp
            parsed_date = datetime.strptime(iso_date, '%Y-%m-%d')
            timestamp = int(parsed_date.timestamp())
            return timestamp
        except (ValueError, TypeError):
            logger.warning(f"⚠️ Could not convert date '{date_str}' to timestamp")
            return None
    
    def _fallback_embeddings(self, texts: List[str]) -> List[List[float]]:
        """Fallback embedding method using simple hash-based vectors"""
        logger.info("🔄 Using fallback hash-based embeddings")
        
        embeddings = []
        for text in texts:
            # Simple hash-based embedding (not recommended for production)
            import hashlib
            hash_obj = hashlib.md5(text.encode())
            hash_bytes = hash_obj.digest()
            
            # Convert to 128-dimensional vector
            vector = []
            for i in range(16):  # 16 bytes * 8 bits = 128 dimensions
                byte_val = hash_bytes[i] if i < len(hash_bytes) else 0
                for j in range(8):
                    bit_val = (byte_val >> j) & 1
                    vector.append(1.0 if bit_val else -1.0)
            
            embeddings.append(vector)
        
        return embeddings
    
    def process_document_with_embeddings(self, document: Dict[str, Any]) -> Tuple[List[str], List[List[float]], List[Dict[str, Any]]]:
        """Process a document and return chunks, embeddings, and metadata"""
        # Filter URLs from document before processing
        filtered_document = self.filter_urls_from_document(document)
        
        # Log URL filtering activity
        original_text = self.extract_text_content(document)
        filtered_text = self.extract_text_content(filtered_document)
        if original_text != filtered_text:
            logger.info(f"🔗 URLs filtered from document {document.get('_id', 'N/A')}")
        
        # Extract text content from filtered document
        text_content = filtered_text
        if not text_content.strip():
            return [], [], []
        
        # Create chunks
        chunks = self.create_chunks(text_content)
        
        # Generate embeddings
        embeddings = self.generate_embeddings(chunks)
        
        # Create metadata for each chunk
        metadata_list = []
        for j, chunk in enumerate(chunks):
            # Extract tagging data - handle both dict and string cases
            tagging_data = filtered_document.get('tagging_data', {})
            if isinstance(tagging_data, dict):
                main_sector = tagging_data.get('mainSector', [])
                therapeutic_area = tagging_data.get('primaryTherapeuticArea', [])
            else:
                # If tagging_data is a string or other type, use empty defaults
                main_sector = []
                therapeutic_area = []
            
            # Extract organization information
            organizations = filtered_document.get('details', {}).get('organizations', [])
            org_name = ""
            if organizations and isinstance(organizations, list) and organizations:
                first_org = organizations[0]
                if isinstance(first_org, dict) and first_org.get('name'):
                    org_name = first_org['name']
                elif isinstance(first_org, str):
                    org_name = first_org
            
            # Extract researchers
            researchers = filtered_document.get('details', {}).get('researchers', [])
            researcher_names = []
            if researchers and isinstance(researchers, list):
                researcher_names = [r for r in researchers if isinstance(r, str)]
            
            # Extract licensing contacts
            licensing_contacts = filtered_document.get('details', {}).get('licensing_contacts', [])
            primary_contact = ""
            if licensing_contacts and isinstance(licensing_contacts, list) and licensing_contacts:
                first_contact = licensing_contacts[0]
                if isinstance(first_contact, dict) and first_contact.get('name'):
                    primary_contact = first_contact['name']
                    if first_contact.get('email'):
                        primary_contact += f" ({first_contact['email']})"
            
            # Extract main sector from processing results
            main_sector_from_classification = ""
            if filtered_document.get('processing_results', {}).get('stage_1', {}).get('classification', {}).get('mainSector'):
                main_sector_from_classification = filtered_document['processing_results']['stage_1']['classification']['mainSector']
            
            # Extract additional tagging data from stage_2
            ip_status = ""
            therapeutic_modalities = ""
            development_phase = ""
            licensing_intent = ""
            university_from_developer_type = ""
            country_region_value = ""
            therapeutic_area_from_stage2 = []
            if filtered_document.get('processing_results', {}).get('stage_2', {}).get('tagging'):
                stage2_tagging = filtered_document['processing_results']['stage_2']['tagging']
                
                if stage2_tagging.get('ipStatus') and isinstance(stage2_tagging['ipStatus'], list):
                    ip_status = ", ".join(stage2_tagging['ipStatus'])
                
                if stage2_tagging.get('therapeuticModalities') and isinstance(stage2_tagging['therapeuticModalities'], list):
                    therapeutic_modalities = ", ".join(stage2_tagging['therapeuticModalities'])
                
                if stage2_tagging.get('developmentPhase') and isinstance(stage2_tagging['developmentPhase'], list):
                    development_phase = ", ".join(stage2_tagging['developmentPhase'])
                
                if stage2_tagging.get('licensingIntent') and isinstance(stage2_tagging['licensingIntent'], list):
                    licensing_intent = ", ".join(stage2_tagging['licensingIntent'])
                
                # Extract therapeutic areas from stage_2 (preferred source)
                if stage2_tagging.get('primaryTherapeuticArea') and isinstance(stage2_tagging['primaryTherapeuticArea'], list):
                    therapeutic_area_from_stage2 = [str(ta) for ta in stage2_tagging['primaryTherapeuticArea'] if ta]

                # Prefer university name from developerType (Academic University)
                try:
                    dev_types = stage2_tagging.get('developerType')
                    if isinstance(dev_types, list):
                        for dev in dev_types:
                            if isinstance(dev, dict):
                                dev_type = (dev.get('type') or '').strip()
                                org = (dev.get('organization') or '').strip()
                                if dev_type.lower() == 'academic university' and org:
                                    university_from_developer_type = org
                                    break
                except Exception:
                    pass

                # Capture country/region as metadata
                try:
                    country_region = stage2_tagging.get('countryRegion')
                    if isinstance(country_region, list) and country_region:
                        country_region_value = ", ".join([str(c) for c in country_region if c])
                    elif isinstance(country_region, str):
                        country_region_value = country_region
                except Exception:
                    pass
            
            # Create metadata dictionary and filter out None values
            chunk_metadata = {
                # IP Identification
                "ip_id": str(filtered_document.get('_id', '')),
                "ip_title": filtered_document.get('details', {}).get('title', ''),
                
                # Chunk Information
                "chunk_index": j,
                "total_chunks": len(chunks),
                "chunk_text_length": len(chunk),
                
                # IP Source Information
                "university": university_from_developer_type or org_name or filtered_document.get('university_name', ''),
                "post_date": normalize_date_to_iso(filtered_document.get('details', {}).get('post_date', '')),
                "post_date_timestamp": self._get_timestamp_from_date(filtered_document.get('details', {}).get('post_date', '')),
                "main_sector": main_sector_from_classification or ", ".join(main_sector) if main_sector else "",
                # Use therapeutic_area from stage_2 if available, otherwise fall back to tagging_data
                "therapeutic_area": ", ".join(therapeutic_area_from_stage2) if therapeutic_area_from_stage2 else (", ".join(therapeutic_area) if therapeutic_area else ""),
                
                # Additional IP Information
                "researchers": ", ".join(researcher_names) if researcher_names else "",
                "licensing_contact": primary_contact,
                "ip_status": ip_status,
                "therapeutic_modalities": therapeutic_modalities,
                "development_phase": development_phase,
                "licensing_intent": licensing_intent,
                "country_region": country_region_value,
                "technology_readiness": filtered_document.get('details', {}).get('summary', ''),
                "has_publications": bool(filtered_document.get('details', {}).get('publications')),
                
                # Processing Information
                "source_collection": "iptechnologies",
                "chunk_type": "comprehensive_extraction",
                
                # Embedding Information
                "embedding_model": self.embedding_model,
                "embedding_dimension": len(embeddings[j]) if j < len(embeddings) else 0
            }
            
            # Filter out None values and empty strings for ChromaDB compatibility
            chunk_metadata = {k: v for k, v in chunk_metadata.items() if v is not None and v != ''}
            
            metadata_list.append(chunk_metadata)
        
        return chunks, embeddings, metadata_list
    
    def get_embedding_model_info(self) -> Dict[str, Any]:
        """Get information about the current embedding model"""
        model = self._load_embedding_model()
        if model is None:
            return {
                "model_name": self.embedding_model,
                "status": "not_loaded",
                "dimension": None
            }
        
        try:
            # Get model dimension by encoding a test sentence
            test_embedding = model.encode("test", convert_to_tensor=False)
            dimension = len(test_embedding) if hasattr(test_embedding, '__len__') else None
            
            return {
                "model_name": self.embedding_model,
                "status": "loaded",
                "dimension": dimension,
                "model_type": type(model).__name__
            }
        except Exception as e:
            return {
                "model_name": self.embedding_model,
                "status": "error",
                "error": str(e),
                "dimension": None
            }
