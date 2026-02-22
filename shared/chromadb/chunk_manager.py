#!/usr/bin/env python3
"""
Chunk Manager Utility
Helps manage and retrieve chunks with IP traceability
"""

import logging
from typing import List, Dict, Any, Optional
from datetime import datetime

logger = logging.getLogger(__name__)

class ChunkManager:
    """Manages chunks and provides IP traceability functions"""
    
    @staticmethod
    def create_chunk_id(ip_id: str, chunk_index: int) -> str:
        """Create a unique chunk identifier"""
        return f"{ip_id}_chunk_{chunk_index:03d}"
    
    @staticmethod
    def extract_ip_info_from_chunk(chunk_metadata: Dict[str, Any]) -> Dict[str, Any]:
        """Extract IP information from chunk metadata"""
        return {
            "ip_id": chunk_metadata.get("ip_id", ""),
            "ip_title": chunk_metadata.get("ip_title", ""),
            "university": chunk_metadata.get("university", ""),
            "chunk_index": chunk_metadata.get("chunk_index", 0),
            "total_chunks": chunk_metadata.get("total_chunks", 0)
        }
    
    @staticmethod
    def group_chunks_by_ip(chunks_with_metadata: List[Dict[str, Any]]) -> Dict[str, List[Dict[str, Any]]]:
        """Group chunks by IP ID for easier management"""
        ip_groups = {}
        
        for chunk_data in chunks_with_metadata:
            ip_id = chunk_data.get("metadata", {}).get("ip_id", "unknown")
            if ip_id not in ip_groups:
                ip_groups[ip_id] = []
            ip_groups[ip_id].append(chunk_data)
        
        # Sort chunks within each IP group by chunk index
        for ip_id in ip_groups:
            ip_groups[ip_id].sort(key=lambda x: x.get("metadata", {}).get("chunk_index", 0))
        
        return ip_groups
    
    @staticmethod
    def reconstruct_ip_from_chunks(chunks_with_metadata: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Reconstruct complete IP information from its chunks"""
        if not chunks_with_metadata:
            return {}
        
        # Get the first chunk to extract IP metadata
        first_chunk = chunks_with_metadata[0]
        metadata = first_chunk.get("metadata", {})
        
        # Extract IP information
        ip_info = {
            "ip_id": metadata.get("ip_id", ""),
            "ip_title": metadata.get("ip_title", ""),
            "university": metadata.get("university", ""),
            "post_date": metadata.get("post_date", ""),
            "main_sector": metadata.get("main_sector", ""),
            "therapeutic_area": metadata.get("therapeutic_area", ""),
            "total_chunks": metadata.get("total_chunks", 0),
            "chunks": []
        }
        
        # Sort chunks by index and reconstruct full text
        sorted_chunks = sorted(chunks_with_metadata, 
                             key=lambda x: x.get("metadata", {}).get("chunk_index", 0))
        
        full_text = ""
        for chunk_data in sorted_chunks:
            chunk_text = chunk_data.get("document", "")
            chunk_metadata = chunk_data.get("metadata", {})
            
            ip_info["chunks"].append({
                "chunk_index": chunk_metadata.get("chunk_index", 0),
                "text": chunk_text,
                "length": chunk_metadata.get("chunk_text_length", 0)
            })
            
            full_text += chunk_text + "\n\n"
        
        ip_info["full_text"] = full_text.strip()
        ip_info["total_text_length"] = len(full_text)
        
        return ip_info
    
    @staticmethod
    def search_chunks_by_ip_criteria(chunks_with_metadata: List[Dict[str, Any]], 
                                   criteria: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Search chunks based on IP criteria (university, sector, etc.)"""
        filtered_chunks = []
        
        for chunk_data in chunks_with_metadata:
            metadata = chunk_data.get("metadata", {})
            matches_criteria = True
            
            for key, value in criteria.items():
                if key in metadata:
                    chunk_value = metadata[key]
                    if isinstance(value, str) and isinstance(chunk_value, str):
                        if value.lower() not in chunk_value.lower():
                            matches_criteria = False
                            break
                    elif value != chunk_value:
                        matches_criteria = False
                        break
            
            if matches_criteria:
                filtered_chunks.append(chunk_data)
        
        return filtered_chunks
    
    @staticmethod
    def get_chunk_statistics(chunks_with_metadata: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Get statistics about chunks"""
        if not chunks_with_metadata:
            return {}
        
        total_chunks = len(chunks_with_metadata)
        unique_ips = set()
        universities = set()
        sectors = set()
        total_text_length = 0
        
        for chunk_data in chunks_with_metadata:
            metadata = chunk_data.get("metadata", {})
            unique_ips.add(metadata.get("ip_id", ""))
            universities.add(metadata.get("university", ""))
            sectors.add(metadata.get("main_sector", ""))
            total_text_length += metadata.get("chunk_text_length", 0)
        
        return {
            "total_chunks": total_chunks,
            "unique_ips": len(unique_ips),
            "universities": len(universities),
            "sectors": len(sectors),
            "average_chunk_length": total_text_length / total_chunks if total_chunks > 0 else 0,
            "total_text_length": total_text_length,
            "unique_universities": list(universities),
            "unique_sectors": list(sectors)
        }
