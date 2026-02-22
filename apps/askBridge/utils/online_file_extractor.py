#!/usr/bin/env python3
"""
Online File Extraction Service
Uses free APIs to extract text from documents without requiring local libraries
"""

import os
import io
import base64
import logging
import requests
from typing import Dict, Any, Optional
from pathlib import Path
import time

logger = logging.getLogger(__name__)

class OnlineFileExtractor:
    """Utility class for extracting text using free online services"""
    
    def __init__(self):
        self.supported_formats = {'.txt', '.pdf', '.doc', '.docx'}
        
        # Free services configuration
        self.services = {
            'pdf_co': {
                'name': 'PDF.co',
                'api_key': 'demo',  # Free demo key
                'base_url': 'https://api.pdf.co/v1',
                'supported_formats': {'.pdf'}
            },
            'convertapi': {
                'name': 'ConvertAPI',
                'api_key': 'demo',  # Free demo key (500 conversions/month)
                'base_url': 'https://v2.convertapi.com',
                'supported_formats': {'.pdf', '.doc', '.docx'}
            }
        }
        
    def is_supported_format(self, filename: str) -> bool:
        """Check if file format is supported"""
        return Path(filename).suffix.lower() in self.supported_formats
    
    def extract_text_from_txt(self, file_content: bytes) -> str:
        """Extract text from .txt file (local processing)"""
        try:
            print(f"📄 [ONLINE_EXTRACTOR] Processing TXT file locally...")
            
            # Try different encodings
            for encoding in ['utf-8', 'latin-1', 'cp1252']:
                try:
                    text = file_content.decode(encoding)
                    print(f"✅ [ONLINE_EXTRACTOR] Successfully decoded TXT with {encoding}")
                    return text.strip()
                except UnicodeDecodeError:
                    continue
            
            # Fallback with error handling
            text = file_content.decode('utf-8', errors='replace')
            print(f"⚠️ [ONLINE_EXTRACTOR] Used UTF-8 with error replacement")
            return text.strip()
            
        except Exception as e:
            print(f"❌ [ONLINE_EXTRACTOR] TXT extraction error: {str(e)}")
            return ""
    
    def extract_text_from_pdf_pdfco(self, file_content: bytes) -> str:
        """Extract text from PDF using PDF.co free API"""
        try:
            print(f"🌐 [ONLINE_EXTRACTOR] Using PDF.co service...")
            
            # Encode file to base64
            encoded_file = base64.b64encode(file_content).decode('utf-8')
            
            # PDF.co text extraction endpoint
            url = "https://api.pdf.co/v1/pdf/convert/to/text"
            
            headers = {
                'Content-Type': 'application/json',
                'x-api-key': 'demo'  # Free demo key
            }
            
            payload = {
                'file': f"data:application/pdf;base64,{encoded_file}",
                'inline': True,
                'pages': "1-10"  # Limit to first 10 pages for demo
            }
            
            response = requests.post(url, json=payload, headers=headers, timeout=30)
            
            if response.status_code == 200:
                result = response.json()
                if result.get('error') is False and 'body' in result:
                    extracted_text = result['body']
                    print(f"✅ [ONLINE_EXTRACTOR] PDF.co extraction successful")
                    return extracted_text.strip()
                else:
                    print(f"❌ [ONLINE_EXTRACTOR] PDF.co error: {result.get('message', 'Unknown error')}")
                    return ""
            else:
                print(f"❌ [ONLINE_EXTRACTOR] PDF.co HTTP error: {response.status_code}")
                return ""
                
        except Exception as e:
            print(f"❌ [ONLINE_EXTRACTOR] PDF.co extraction failed: {str(e)}")
            return ""
    
    def extract_text_from_convertapi(self, file_content: bytes, file_extension: str) -> str:
        """Extract text using ConvertAPI (fallback service)"""
        try:
            print(f"🌐 [ONLINE_EXTRACTOR] Using ConvertAPI service...")
            
            # ConvertAPI endpoint for document to text conversion
            format_from = file_extension.replace('.', '')
            url = f"https://v2.convertapi.com/convert/{format_from}/to/txt"
            
            # Parameters for free tier
            params = {
                'Secret': 'demo',  # Free demo secret
                'StoreFile': 'false'  # Don't store on their servers
            }
            
            files = {
                'File': ('document' + file_extension, file_content, 'application/octet-stream')
            }
            
            response = requests.post(url, files=files, data=params, timeout=45)
            
            if response.status_code == 200:
                result = response.json()
                if 'Files' in result and len(result['Files']) > 0:
                    file_url = result['Files'][0]['Url']
                    
                    # Download the converted text
                    text_response = requests.get(file_url, timeout=30)
                    if text_response.status_code == 200:
                        extracted_text = text_response.text
                        print(f"✅ [ONLINE_EXTRACTOR] ConvertAPI extraction successful")
                        return extracted_text.strip()
                    else:
                        print(f"❌ [ONLINE_EXTRACTOR] Failed to download converted file")
                        return ""
                else:
                    print(f"❌ [ONLINE_EXTRACTOR] ConvertAPI no files returned")
                    return ""
            else:
                print(f"❌ [ONLINE_EXTRACTOR] ConvertAPI HTTP error: {response.status_code}")
                return ""
                
        except Exception as e:
            print(f"❌ [ONLINE_EXTRACTOR] ConvertAPI extraction failed: {str(e)}")
            return ""
    
    def extract_text_fallback_local(self, file_content: bytes, filename: str) -> str:
        """Fallback to basic local extraction if online services fail"""
        try:
            print(f"🔧 [ONLINE_EXTRACTOR] Using local fallback extraction...")
            
            file_extension = Path(filename).suffix.lower()
            
            if file_extension == '.txt':
                return self.extract_text_from_txt(file_content)
            
            # For other formats, try simple text extraction patterns
            try:
                # Try to decode as text (works sometimes with simple formats)
                text = file_content.decode('utf-8', errors='ignore')
                
                # Basic cleanup for common document patterns
                import re
                # Remove common binary markers
                text = re.sub(r'[^\w\s\.\,\!\?\;\:\-\(\)\[\]\{\}\"\'\/\\]', ' ', text)
                # Clean up whitespace
                text = re.sub(r'\s+', ' ', text).strip()
                
                if len(text) > 50:  # If we got reasonable text
                    print(f"✅ [ONLINE_EXTRACTOR] Local fallback extraction successful")
                    return text[:10000]  # Limit length
                
            except:
                pass
            
            return f"Unable to extract text from {file_extension} file. Please convert to .txt format or try a different file."
            
        except Exception as e:
            print(f"❌ [ONLINE_EXTRACTOR] Local fallback failed: {str(e)}")
            return f"Error processing file: {str(e)}"
    
    def extract_text(self, filename: str, file_content: bytes) -> Dict[str, Any]:
        """
        Main method to extract text using online services with fallbacks
        
        Args:
            filename: Name of the uploaded file
            file_content: Binary content of the file
            
        Returns:
            Dict containing extracted text and metadata
        """
        print(f"\n📁 [ONLINE_EXTRACTOR] Processing file: {filename}")
        
        if not self.is_supported_format(filename):
            error_msg = f"Unsupported file format. Supported formats: {', '.join(self.supported_formats)}"
            print(f"❌ [ONLINE_EXTRACTOR] {error_msg}")
            return {
                "success": False,
                "error": error_msg,
                "filename": filename,
                "text": ""
            }
        
        file_size = len(file_content)
        print(f"📊 [ONLINE_EXTRACTOR] File size: {file_size} bytes")
        
        # Size limit check (5MB for online services)
        if file_size > 5 * 1024 * 1024:
            error_msg = "File too large for online extraction. Maximum size is 5MB."
            print(f"❌ [ONLINE_EXTRACTOR] {error_msg}")
            return {
                "success": False,
                "error": error_msg,
                "filename": filename,
                "text": ""
            }
        
        file_extension = Path(filename).suffix.lower()
        extracted_text = ""
        
        try:
            # Strategy: Try multiple services in order
            if file_extension == '.txt':
                # Process TXT files locally (no API needed)
                extracted_text = self.extract_text_from_txt(file_content)
                
            elif file_extension == '.pdf':
                # Try PDF.co first for PDFs
                print(f"🎯 [ONLINE_EXTRACTOR] Trying PDF.co for PDF extraction...")
                extracted_text = self.extract_text_from_pdf_pdfco(file_content)
                
                # Fallback to ConvertAPI if PDF.co fails
                if not extracted_text or len(extracted_text.strip()) < 10:
                    print(f"🔄 [ONLINE_EXTRACTOR] PDF.co failed, trying ConvertAPI...")
                    time.sleep(1)  # Brief delay between API calls
                    extracted_text = self.extract_text_from_convertapi(file_content, file_extension)
                
            elif file_extension in ['.jpg', '.jpeg', '.png', '.gif', '.webp', '.svg']:
                # For image files, we'll extract basic metadata and return a description
                print(f"🖼️ [ONLINE_EXTRACTOR] Processing image file: {filename}")
                extracted_text = f"[Image file: {filename}] - Image content cannot be directly processed as text. Please describe the image content in your query."
                
            else:
                error_msg = f"Unsupported file extension: {file_extension}. Only PDF, TXT, and image files (JPG, PNG, GIF, WebP, SVG) are allowed."
                print(f"❌ [ONLINE_EXTRACTOR] {error_msg}")
                return {
                    "success": False,
                    "error": error_msg,
                    "filename": filename,
                    "text": "",
                    "word_count": 0,
                    "file_size": len(file_content),
                    "file_type": file_extension,
                }
            
            # Final fallback if all online services fail
            if not extracted_text or len(extracted_text.strip()) < 10:
                print(f"🔄 [ONLINE_EXTRACTOR] Online services failed, trying local fallback...")
                extracted_text = self.extract_text_fallback_local(file_content, filename)
            
            # Validate extracted text
            if not extracted_text or len(extracted_text.strip()) == 0:
                error_msg = "No text content could be extracted from the file."
                print(f"⚠️ [ONLINE_EXTRACTOR] {error_msg}")
                return {
                    "success": False,
                    "error": error_msg,
                    "filename": filename,
                    "text": ""
                }
            
            # Truncate very long text (limit to ~30k characters for free services)
            if len(extracted_text) > 30000:
                extracted_text = extracted_text[:30000] + "\n\n[Text truncated due to length...]"
                print(f"✂️ [ONLINE_EXTRACTOR] Text truncated to 30k characters")
            
            word_count = len(extracted_text.split())
            print(f"✅ [ONLINE_EXTRACTOR] Successfully extracted {word_count} words from {filename}")
            
            return {
                "success": True,
                "filename": filename,
                "file_size": file_size,
                "file_type": file_extension,
                "text": extracted_text,
                "word_count": word_count,
                "extraction_method": "online_service",
                "error": None
            }
            
        except Exception as e:
            error_msg = f"Failed to extract text from {filename}: {str(e)}"
            print(f"❌ [ONLINE_EXTRACTOR] {error_msg}")
            logger.error(f"Online extraction error: {e}")
            return {
                "success": False,
                "error": error_msg,
                "filename": filename,
                "text": "",
                "extraction_method": "failed"
            }

def create_combined_query(original_query: str, file_data: Dict[str, Any]) -> str:
    """
    Combine the original user query with extracted file data
    
    Args:
        original_query: The user's original question
        file_data: Dictionary containing extracted file information
        
    Returns:
        Combined query string for the agent
    """
    if not file_data.get("success") or not file_data.get("text"):
        print(f"⚠️ [QUERY_COMBINER] No file data to combine")
        return original_query
    
    print(f"🔗 [QUERY_COMBINER] Combining query with file data from {file_data['filename']}")
    
    file_text = file_data["text"]
    filename = file_data["filename"]
    
    # Create a structured combined query
    combined_query = f"""User Query: {original_query}

Attached Document: {filename}
Document Content:
{file_text}

Please analyze both the user's query and the attached document content to provide a comprehensive response. The document may contain relevant patent information, research details, or technical specifications that should be considered in your analysis."""

    print(f"📝 [QUERY_COMBINER] Combined query length: {len(combined_query)} characters")
    
    return combined_query

# Example usage and testing
if __name__ == "__main__":
    extractor = OnlineFileExtractor()
    
    # Test with a simple text file
    test_text = "This is a test patent document about CRISPR gene editing technology for cancer treatment."
    
    result = extractor.extract_text("test_patent.txt", test_text.encode('utf-8'))
    print(f"\nTest Result: {result}")
    
    if result["success"]:
        combined = create_combined_query(
            "Do you have any patents similar to this?", 
            result
        )
        print(f"\nCombined Query Preview:\n{combined[:200]}...")