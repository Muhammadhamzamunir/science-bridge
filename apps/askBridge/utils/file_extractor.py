#!/usr/bin/env python3
"""
File extraction utilities for .txt, .pdf, and .doc/.docx files
Extracts text content for combination with user queries
"""

import os
import io
import logging
from typing import Dict, Any, Optional
from pathlib import Path

logger = logging.getLogger(__name__)

class FileExtractor:
    """Utility class for extracting text from various file formats"""
    
    def __init__(self):
        self.supported_formats = {'.txt', '.pdf', '.doc', '.docx'}
        
    def is_supported_format(self, filename: str) -> bool:
        """Check if file format is supported"""
        return Path(filename).suffix.lower() in self.supported_formats
    
    def extract_text_from_txt(self, file_content: bytes) -> str:
        """Extract text from .txt file"""
        try:
            print(f"📄 [FILE_EXTRACTOR] Extracting from TXT file...")
            # Try different encodings
            for encoding in ['utf-8', 'latin-1', 'cp1252']:
                try:
                    text = file_content.decode(encoding)
                    print(f"✅ [FILE_EXTRACTOR] Successfully decoded with {encoding}")
                    return text.strip()
                except UnicodeDecodeError:
                    continue
            
            # If all encodings fail, use utf-8 with error handling
            text = file_content.decode('utf-8', errors='replace')
            print(f"⚠️ [FILE_EXTRACTOR] Used UTF-8 with error replacement")
            return text.strip()
            
        except Exception as e:
            print(f"❌ [FILE_EXTRACTOR] TXT extraction error: {str(e)}")
            logger.error(f"TXT extraction failed: {e}")
            return ""
    
    def extract_text_from_pdf(self, file_content: bytes) -> str:
        """Extract text from .pdf file"""
        try:
            print(f"📄 [FILE_EXTRACTOR] Extracting from PDF file...")
            
            # Try PyPDF2 first
            try:
                import PyPDF2
                pdf_file = io.BytesIO(file_content)
                pdf_reader = PyPDF2.PdfReader(pdf_file)
                
                text = ""
                for page_num, page in enumerate(pdf_reader.pages):
                    page_text = page.extract_text()
                    text += page_text + "\n"
                    print(f"📖 [FILE_EXTRACTOR] Extracted page {page_num + 1}")
                
                if text.strip():
                    print(f"✅ [FILE_EXTRACTOR] PDF extraction successful with PyPDF2")
                    return text.strip()
                    
            except ImportError:
                print(f"⚠️ [FILE_EXTRACTOR] PyPDF2 not available, trying pdfplumber...")
                
            # Try pdfplumber as fallback
            try:
                import pdfplumber
                pdf_file = io.BytesIO(file_content)
                
                text = ""
                with pdfplumber.open(pdf_file) as pdf:
                    for page_num, page in enumerate(pdf.pages):
                        page_text = page.extract_text()
                        if page_text:
                            text += page_text + "\n"
                        print(f"📖 [FILE_EXTRACTOR] Extracted page {page_num + 1}")
                
                if text.strip():
                    print(f"✅ [FILE_EXTRACTOR] PDF extraction successful with pdfplumber")
                    return text.strip()
                    
            except ImportError:
                print(f"❌ [FILE_EXTRACTOR] No PDF libraries available (PyPDF2, pdfplumber)")
                return "Error: PDF processing libraries not installed. Please install PyPDF2 or pdfplumber."
            
        except Exception as e:
            print(f"❌ [FILE_EXTRACTOR] PDF extraction error: {str(e)}")
            logger.error(f"PDF extraction failed: {e}")
            return f"Error extracting PDF: {str(e)}"
    
    def extract_text_from_doc(self, file_content: bytes, is_docx: bool = False) -> str:
        """Extract text from .doc or .docx file"""
        try:
            if is_docx:
                print(f"📄 [FILE_EXTRACTOR] Extracting from DOCX file...")
                return self._extract_docx(file_content)
            else:
                print(f"📄 [FILE_EXTRACTOR] Extracting from DOC file...")
                return self._extract_doc(file_content)
                
        except Exception as e:
            print(f"❌ [FILE_EXTRACTOR] DOC extraction error: {str(e)}")
            logger.error(f"DOC extraction failed: {e}")
            return f"Error extracting DOC file: {str(e)}"
    
    def _extract_docx(self, file_content: bytes) -> str:
        """Extract text from .docx file using python-docx"""
        try:
            import docx
            doc_file = io.BytesIO(file_content)
            doc = docx.Document(doc_file)
            
            text = ""
            for paragraph in doc.paragraphs:
                text += paragraph.text + "\n"
            
            # Also extract text from tables
            for table in doc.tables:
                for row in table.rows:
                    for cell in row.cells:
                        text += cell.text + " "
                    text += "\n"
            
            print(f"✅ [FILE_EXTRACTOR] DOCX extraction successful")
            return text.strip()
            
        except ImportError:
            print(f"❌ [FILE_EXTRACTOR] python-docx not available")
            return "Error: python-docx library not installed. Please install python-docx."
        except Exception as e:
            raise e
    
    def _extract_doc(self, file_content: bytes) -> str:
        """Extract text from .doc file using python-docx2txt or other methods"""
        try:
            # Try docx2txt for .doc files
            import docx2txt
            doc_file = io.BytesIO(file_content)
            text = docx2txt.process(doc_file)
            
            if text and text.strip():
                print(f"✅ [FILE_EXTRACTOR] DOC extraction successful with docx2txt")
                return text.strip()
            else:
                print(f"⚠️ [FILE_EXTRACTOR] docx2txt returned empty text")
                
        except ImportError:
            print(f"⚠️ [FILE_EXTRACTOR] docx2txt not available")
        except Exception as e:
            print(f"⚠️ [FILE_EXTRACTOR] docx2txt failed: {str(e)}")
        
        # Fallback message
        return "Error: .doc file processing requires additional libraries. Please convert to .docx or .txt format."
    
    def extract_text(self, filename: str, file_content: bytes) -> Dict[str, Any]:
        """
        Main method to extract text from any supported file format
        
        Args:
            filename: Name of the uploaded file
            file_content: Binary content of the file
            
        Returns:
            Dict containing extracted text and metadata
        """
        print(f"\n📁 [FILE_EXTRACTOR] Processing file: {filename}")
        
        if not self.is_supported_format(filename):
            error_msg = f"Unsupported file format. Supported formats: {', '.join(self.supported_formats)}"
            print(f"❌ [FILE_EXTRACTOR] {error_msg}")
            return {
                "success": False,
                "error": error_msg,
                "filename": filename,
                "text": ""
            }
        
        file_size = len(file_content)
        print(f"📊 [FILE_EXTRACTOR] File size: {file_size} bytes")
        
        # Size limit check (10MB)
        if file_size > 10 * 1024 * 1024:
            error_msg = "File too large. Maximum size is 10MB."
            print(f"❌ [FILE_EXTRACTOR] {error_msg}")
            return {
                "success": False,
                "error": error_msg,
                "filename": filename,
                "text": ""
            }
        
        file_extension = Path(filename).suffix.lower()
        extracted_text = ""
        
        try:
            if file_extension == '.txt':
                extracted_text = self.extract_text_from_txt(file_content)
            elif file_extension == '.pdf':
                extracted_text = self.extract_text_from_pdf(file_content)
            elif file_extension in ['.jpg', '.jpeg', '.png', '.gif', '.webp', '.svg']:
                # For image files, we'll extract basic metadata and return a description
                extracted_text = f"[Image file: {filename}] - Image content cannot be directly processed as text. Please describe the image content in your query."
            else:
                error_msg = f"Unsupported file extension: {file_extension}. Only PDF, TXT, and image files (JPG, PNG, GIF, WebP, SVG) are allowed."
                print(f"❌ [FILE_EXTRACTOR] {error_msg}")
                return {
                    "success": False,
                    "error": error_msg,
                    "filename": filename,
                    "text": ""
                }
            
            # Basic text validation
            if not extracted_text or len(extracted_text.strip()) == 0:
                error_msg = "No text content could be extracted from the file."
                print(f"⚠️ [FILE_EXTRACTOR] {error_msg}")
                return {
                    "success": False,
                    "error": error_msg,
                    "filename": filename,
                    "text": ""
                }
            
            # Truncate very long text (limit to ~50k characters)
            if len(extracted_text) > 50000:
                extracted_text = extracted_text[:50000] + "\n\n[Text truncated due to length...]"
                print(f"✂️ [FILE_EXTRACTOR] Text truncated to 50k characters")
            
            word_count = len(extracted_text.split())
            print(f"✅ [FILE_EXTRACTOR] Successfully extracted {word_count} words from {filename}")
            
            return {
                "success": True,
                "filename": filename,
                "file_size": file_size,
                "file_type": file_extension,
                "text": extracted_text,
                "word_count": word_count,
                "error": None
            }
            
        except Exception as e:
            error_msg = f"Failed to extract text from {filename}: {str(e)}"
            print(f"❌ [FILE_EXTRACTOR] {error_msg}")
            logger.error(f"File extraction error: {e}")
            return {
                "success": False,
                "error": error_msg,
                "filename": filename,
                "text": ""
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
    extractor = FileExtractor()
    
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