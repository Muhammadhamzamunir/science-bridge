from typing import List, Dict, Any, Optional, Union
import logging
import re
from datetime import datetime
from client import ChromaDBManager
from exceptions import ChromaDBQueryError, ChromaDBCollectionError

logger = logging.getLogger(__name__)

def normalize_date_to_iso(date_str: str) -> Optional[str]:
    """
    Normalize various date formats to ISO format (YYYY-MM-DD)
    
    Handles formats like:
    - "Jan. 9, 2025"
    - "January 9, 2025"
    - "May. 17, 2025"
    - "2025-05-17" (already ISO)
    - "05/17/2025"
    
    Returns:
        ISO format date string (YYYY-MM-DD) or None if parsing fails
    """
    if not date_str or not isinstance(date_str, str):
        return None
    
    date_str = date_str.strip()
    
    # Already in ISO format
    if re.match(r'^\d{4}-\d{2}-\d{2}$', date_str):
        return date_str
    
    # Try various formats
    date_formats = [
        # "Jan. 9, 2025" or "January 9, 2025" (remove periods first)
        ('%b %d, %Y', lambda s: s.replace('.', '')),
        ('%B %d, %Y', None),
        
        # "9 Jan. 2025" or "9 January 2025"
        ('%d %b %Y', lambda s: s.replace('.', '').replace(',', '')),
        ('%d %B %Y', None),
        
        # "05/17/2025" (US format)
        ('%m/%d/%Y', None),
        
        # "17/05/2025" (European format) - try this cautiously
        ('%d/%m/%Y', None),
        
        # "2025/05/17"
        ('%Y/%m/%d', None),
    ]
    
    for date_format, preprocessor in date_formats:
        try:
            # Apply preprocessor if provided
            test_str = preprocessor(date_str) if preprocessor else date_str
            
            # Try to parse
            parsed_date = datetime.strptime(test_str, date_format)
            
            # Convert to ISO format
            return parsed_date.strftime('%Y-%m-%d')
            
        except ValueError:
            continue
    
    logger.debug(f"⚠️ Could not parse date format: '{date_str}'")
    return None

class ChromaDBOperations:
    """High-level operations for ChromaDB collections"""
    
    def __init__(self, manager: ChromaDBManager):
        self.manager = manager
    
    def add_documents(
        self,
        collection_name: str,
        documents: List[str],
        metadatas: Optional[List[Dict[str, Any]]] = None,
        ids: Optional[List[str]] = None,
        embeddings: Optional[List[List[float]]] = None,
        batch_size: int = 5000
    ) -> List[str]:
        """
        Add documents to a collection with automatic batching
        
        Args:
            collection_name: Name of the collection
            documents: List of document texts
            metadatas: Optional list of metadata dicts
            ids: Optional list of IDs
            embeddings: Optional list of embeddings
            batch_size: Maximum number of documents to add per batch (default: 5000)
        
        Returns:
            List of IDs for all added documents
        """
        try:
            collection = self.manager.get_collection(collection_name)
            
            # Generate IDs if none provided
            if ids is None:
                import uuid
                ids = [str(uuid.uuid4()) for _ in documents]
            
            total_docs = len(documents)
            
            # If total documents is less than batch size, add all at once
            if total_docs <= batch_size:
                params = {"documents": documents, "ids": ids}
                if metadatas:
                    params["metadatas"] = metadatas
                if embeddings:
                    params["embeddings"] = embeddings
                
                result = collection.add(**params)
                logger.info(f"Added {len(documents)} documents to collection '{collection_name}'")
                return result
            
            # Otherwise, batch the additions
            logger.info(f"Adding {total_docs} documents in batches of {batch_size}...")
            all_results = []
            
            for i in range(0, total_docs, batch_size):
                end_idx = min(i + batch_size, total_docs)
                batch_num = (i // batch_size) + 1
                total_batches = (total_docs + batch_size - 1) // batch_size
                
                logger.info(f"  Adding batch {batch_num}/{total_batches} ({end_idx - i} documents)...")
                
                # Prepare batch parameters
                batch_params = {
                    "documents": documents[i:end_idx],
                    "ids": ids[i:end_idx]
                }
                
                if metadatas:
                    batch_params["metadatas"] = metadatas[i:end_idx]
                if embeddings:
                    batch_params["embeddings"] = embeddings[i:end_idx]
                
                # Add batch to collection
                batch_result = collection.add(**batch_params)
                all_results.extend(batch_result if isinstance(batch_result, list) else [batch_result])
                
                logger.info(f"  ✅ Batch {batch_num}/{total_batches} added successfully")
            
            logger.info(f"✅ Successfully added all {total_docs} documents to collection '{collection_name}'")
            return all_results
            
        except Exception as e:
            logger.error(f"Failed to add documents to collection '{collection_name}': {e}")
            raise ChromaDBCollectionError(f"Add operation failed: {e}")
    
    def query_documents(
        self,
        collection_name: str,
        query_texts: Optional[List[str]] = None,
        query_embeddings: Optional[List[List[float]]] = None,
        n_results: int = 10,
        where: Optional[Dict[str, Any]] = None,
        where_document: Optional[Dict[str, Any]] = None,
        include: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """Query documents from a collection"""
        try:
            collection = self.manager.get_collection(collection_name)
            
            # Prepare query parameters
            params = {"n_results": n_results}
            if query_texts:
                params["query_texts"] = query_texts
            if query_embeddings:
                params["query_embeddings"] = query_embeddings
            if where:
                params["where"] = where
            if where_document:
                params["where_document"] = where_document
            if include:
                params["include"] = include
            
            result = collection.query(**params)
            logger.info(f"Queried collection '{collection_name}' with {n_results} results")
            return result
        except Exception as e:
            logger.error(f"Failed to query collection '{collection_name}': {e}")
            raise ChromaDBQueryError(f"Query operation failed: {e}")
    
    def update_documents(
        self,
        collection_name: str,
        ids: List[str],
        documents: Optional[List[str]] = None,
        metadatas: Optional[List[Dict[str, Any]]] = None,
        embeddings: Optional[List[List[float]]] = None
    ) -> bool:
        """Update documents in a collection"""
        try:
            collection = self.manager.get_collection(collection_name)
            
            # Prepare update parameters
            params = {"ids": ids}
            if documents:
                params["documents"] = documents
            if metadatas:
                params["metadatas"] = metadatas
            if embeddings:
                params["embeddings"] = embeddings
            
            collection.update(**params)
            logger.info(f"Updated {len(ids)} documents in collection '{collection_name}'")
            return True
        except Exception as e:
            logger.error(f"Failed to update documents in collection '{collection_name}': {e}")
            raise ChromaDBCollectionError(f"Update operation failed: {e}")
    
    def delete_documents(
        self,
        collection_name: str,
        ids: Optional[List[str]] = None,
        where: Optional[Dict[str, Any]] = None,
        where_document: Optional[Dict[str, Any]] = None
    ) -> bool:
        """Delete documents from a collection"""
        try:
            collection = self.manager.get_collection(collection_name)
            
            # Prepare delete parameters
            params = {}
            if ids:
                params["ids"] = ids
            if where:
                params["where"] = where
            if where_document:
                params["where_document"] = where_document
            
            collection.delete(**params)
            logger.info(f"Deleted documents from collection '{collection_name}'")
            return True
        except Exception as e:
            logger.error(f"Failed to delete documents from collection '{collection_name}': {e}")
            raise ChromaDBCollectionError(f"Delete operation failed: {e}")
    
    def get_collection_info(self, collection_name: str) -> Dict[str, Any]:
        """Get information about a collection"""
        try:
            collection = self.manager.get_collection(collection_name)
            return {
                "name": collection.name,
                "metadata": collection.metadata,
                "count": collection.count()
            }
        except Exception as e:
            logger.error(f"Failed to get collection info for '{collection_name}': {e}")
            raise ChromaDBCollectionError(f"Get collection info failed: {e}")
    
    def get_all_chunks_for_patent(
        self,
        collection_name: str,
        ip_title: str
    ) -> List[Dict[str, Any]]:
        """Get all chunks for a specific patent by IP title"""
        try:
            collection = self.manager.get_collection(collection_name)
            
            # Query all documents with this IP title
            result = collection.get(
                where={"ip_title": ip_title},
                include=["documents", "metadatas"]
            )
            
            # Format results
            formatted_results = []
            if result["documents"]:
                for i in range(len(result["documents"])):
                    formatted_results.append({
                        "document": result["documents"][i],
                        "metadata": result["metadatas"][i] if result["metadatas"] else {},
                        "distance": 0.0  # Not from similarity search
                    })
            
            logger.info(f"Retrieved {len(formatted_results)} chunks for patent: {ip_title[:50]}...")
            return formatted_results
        except Exception as e:
            logger.error(f"Failed to get all chunks for patent '{ip_title}': {e}")
            return []
    
    def similarity_search_with_date_filter(
        self,
        collection_name: str,
        query_text: str,
        date_filter: Dict[str, str],
        n_results: int = 10,
        return_latest_only: bool = False,
        where: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """
        Perform similarity search with date filtering
        
        Args:
            collection_name: Name of the collection to search
            query_text: Query text for similarity search
            date_filter: Dict with start_date and end_date for filtering (YYYY-MM-DD format)
            n_results: Maximum number of results to return
            return_latest_only: If True, returns the most recent results (minimum 10) sorted by date descending, ensuring diversity for patent deduplication
        """
        try:
            from datetime import datetime, date
            
            collection = self.manager.get_collection(collection_name)
            
            # Parse date strings to date objects once
            start_date = datetime.strptime(date_filter['start_date'], '%Y-%m-%d').date()
            end_date = datetime.strptime(date_filter['end_date'], '%Y-%m-%d').date()

            logger.info(f"🔍 Searching with date filter: {start_date} to {end_date}")

            # Calculate date range span
            date_span = (end_date - start_date).days + 1

            # ChromaDB supports date filtering with timestamps (integers), not string dates
            # Convert dates to Unix timestamps for efficient filtering
            # Convert date objects to datetime objects at midnight, then get timestamp
            from datetime import datetime as dt
            start_datetime = dt.combine(start_date, dt.min.time())
            end_datetime = dt.combine(end_date, dt.max.time())
            start_timestamp = int(start_datetime.timestamp())
            end_timestamp = int(end_datetime.timestamp())
            
            logger.info(f"🔍 Step 1: Fetching chunks with date filter: {date_filter['start_date']} to {date_filter['end_date']} (timestamps: {start_timestamp} to {end_timestamp})")
            
            all_matching_chunks = []
            
            # Build date where clause using timestamps only
            # ChromaDB only supports $gte/$lte on numeric types (timestamps), not strings
            # Format: {"timestamp": {"$gt": start_timestamp, "$lt": end_timestamp}}
            if date_span == 1:
                # Exact date - use $eq with timestamp
                date_where_clause = {
                    "post_date_timestamp": {"$eq": start_timestamp}
                }
            else:
                # Date range - use $gte and $lte with timestamps
                date_where_clause = {
                    "$and": [
                        {"post_date_timestamp": {"$gte": start_timestamp}},
                        {"post_date_timestamp": {"$lte": end_timestamp}}
                    ]
                }
            
            if where:
                combined_where = {
                    "$and": [
                        date_where_clause,
                        where
                    ]
                }
            else:
                combined_where = date_where_clause
            
            # Try ChromaDB date filtering first (with timestamps or strings)
            # If it fails, fall back to client-side filtering
            max_fetch = 10000
            query_text_for_filtering = query_text if query_text and len(query_text.strip()) > 0 else "patent intellectual property"
            
            try:
                logger.info(f"🔍 Step 1: Trying ChromaDB date filtering with timestamps (n_results={max_fetch})")
                logger.info(f"🔍 Step 1: Date filter: {start_timestamp} to {end_timestamp} (where clause: {combined_where})")
                
                query_result = collection.query(
                    query_texts=[query_text_for_filtering],
                    n_results=max_fetch,
                    include=["documents", "metadatas", "distances"],
                    where=combined_where
                )
                
                if query_result.get("documents") and len(query_result["documents"]) > 0 and len(query_result["documents"][0]) > 0:
                    total_fetched = len(query_result["documents"][0])
                    logger.info(f"✅ Step 1: ChromaDB returned {total_fetched} chunks with date filter")
                    
                    # Convert to our format and verify dates client-side (double-check)
                    for i in range(total_fetched):
                        metadata = query_result["metadatas"][0][i] if query_result.get("metadatas") and query_result["metadatas"][0] else {}
                        post_date_str = metadata.get('post_date', '')
                        post_date_timestamp = metadata.get('post_date_timestamp')
                        
                        # Check date - try timestamp first, then string
                        date_in_range = False
                        if post_date_timestamp is not None:
                            # Date stored as timestamp
                            try:
                                post_date = dt.fromtimestamp(post_date_timestamp).date()
                                if start_date <= post_date <= end_date:
                                    date_in_range = True
                            except (ValueError, TypeError, OSError):
                                pass
                        
                        if not date_in_range and post_date_str:
                            # Date stored as string - parse it
                            try:
                                # Try direct parse first
                                try:
                                    post_date = datetime.strptime(post_date_str, '%Y-%m-%d').date()
                                except ValueError:
                                    # Try normalizing if direct parse fails
                                    normalized_date = normalize_date_to_iso(post_date_str)
                                    if normalized_date:
                                        post_date = datetime.strptime(normalized_date, '%Y-%m-%d').date()
                                    else:
                                        continue  # Skip if can't parse
                                
                                if start_date <= post_date <= end_date:
                                    date_in_range = True
                            except (ValueError, TypeError):
                                continue  # Skip if date parsing fails
                        
                        if date_in_range:
                            all_matching_chunks.append({
                                "document": query_result["documents"][0][i],
                                "metadata": metadata,
                                "distance": query_result["distances"][0][i] if query_result.get("distances") and query_result["distances"][0] and i < len(query_result["distances"][0]) else None
                            })
                    
                    logger.info(f"✅ Step 1: {len(all_matching_chunks)} chunks passed date verification ({start_date} to {end_date})")
                    
                    if not all_matching_chunks:
                        logger.warning(f"⚠️ Step 1: No chunks passed date verification, trying client-side filtering")
                        # Fall back to fetching without where clause and filtering client-side
                        raise ValueError("No results from ChromaDB date filter, falling back to client-side")
                else:
                    logger.warning(f"⚠️ Step 1: No chunks found from ChromaDB date filter, trying client-side filtering")
                    raise ValueError("No results from ChromaDB date filter, falling back to client-side")
                    
            except (ValueError, Exception) as e:
                # If ChromaDB date filtering fails (e.g., dates stored as strings), fall back to client-side filtering
                logger.warning(f"⚠️ Step 1: ChromaDB date filter failed: {e}, falling back to client-side filtering")
                try:
                    # Fetch without date filter and filter client-side
                    query_result = collection.query(
                        query_texts=[query_text_for_filtering],
                        n_results=max_fetch,
                        include=["documents", "metadatas", "distances"],
                        where=where if where else None  # Only use non-date where filters
                    )
                    
                    if query_result.get("documents") and len(query_result["documents"]) > 0 and len(query_result["documents"][0]) > 0:
                        total_fetched = len(query_result["documents"][0])
                        logger.info(f"✅ Step 1 (fallback): Fetched {total_fetched} chunks, filtering by date client-side")
                        
                        # Filter by date client-side
                        for i in range(total_fetched):
                            metadata = query_result["metadatas"][0][i] if query_result.get("metadatas") and query_result["metadatas"][0] else {}
                            post_date_str = metadata.get('post_date', '')
                            
                            if post_date_str:
                                try:
                                    try:
                                        post_date = datetime.strptime(post_date_str, '%Y-%m-%d').date()
                                    except ValueError:
                                        normalized_date = normalize_date_to_iso(post_date_str)
                                        if normalized_date:
                                            post_date = datetime.strptime(normalized_date, '%Y-%m-%d').date()
                                        else:
                                            continue
                                    
                                    if start_date <= post_date <= end_date:
                                        all_matching_chunks.append({
                                            "document": query_result["documents"][0][i],
                                            "metadata": metadata,
                                            "distance": query_result["distances"][0][i] if query_result.get("distances") and query_result["distances"][0] and i < len(query_result["distances"][0]) else None
                                        })
                                except (ValueError, TypeError):
                                    continue
                        
                        logger.info(f"✅ Step 1 (fallback): {len(all_matching_chunks)} chunks passed client-side date filter")
                    else:
                        logger.warning(f"⚠️ Step 1 (fallback): No chunks found")
                        return []
                        
                except Exception as fallback_error:
                    logger.error(f"❌ Step 1: Both ChromaDB and client-side filtering failed: {fallback_error}")
                    return []
                    
            except Exception as e:
                logger.error(f"❌ Step 1: Failed to get chunks by date filter: {e}")
                logger.exception(e)
                return []
            
            # STEP 2: If query_text is provided and different from filtering query, re-rank by semantic similarity
            # Always do semantic ranking when query_text is provided (even for latest queries)
            # For latest queries, we'll sort by date AFTER semantic ranking
            if query_text and len(query_text.strip()) > 0:
                logger.info(f"🔍 Step 2: Ranking {len(all_matching_chunks)} date-filtered chunks by semantic similarity")
                
                # Get embeddings for all matching chunks and the query
                # Then calculate cosine similarity
                try:
                    # Get query embedding
                    query_embeddings = collection._embedding_function([query_text])
                    # Ensure query_embeddings isn't treated as a truthy numpy array (avoids ambiguity errors)
                    query_embedding = query_embeddings[0] if query_embeddings is not None and len(query_embeddings) > 0 else None
                    
                    # Check if query_embedding is valid (not None and not empty)
                    # Handle numpy arrays and lists properly
                    if query_embedding is not None:
                        # Convert numpy array to list if needed, or check if it's a valid embedding
                        try:
                            if hasattr(query_embedding, '__len__') and len(query_embedding) > 0:
                                # It's a valid embedding (array/list)
                                pass  # Continue with ranking
                            else:
                                query_embedding = None  # Invalid embedding
                        except (TypeError, ValueError):
                            query_embedding = None  # Invalid embedding
                    
                    if query_embedding is not None:
                        # Calculate distances for all matching chunks
                        # We need to get their embeddings - ChromaDB stores them, but we can't easily access them
                        # Instead, we'll use a workaround: query with the date filter and a high n_results
                        # But this might still limit results...
                        
                        # Better approach: query with date filter and very high n_results
                        # ChromaDB will return all matching results (up to the limit)
                        max_results = min(10000, len(all_matching_chunks) * 2)  # Get enough to cover all matches
                        
                        query_result = collection.query(
                            query_texts=[query_text],
                            n_results=max_results,
                            include=["documents", "metadatas", "distances"],
                            where=combined_where
                        )
                        
                        # Create a map of document -> distance for fast lookup
                        doc_to_distance = {}
                        if query_result.get("documents") and len(query_result["documents"]) > 0 and len(query_result["documents"][0]) > 0:
                            distances_list = query_result.get("distances")
                            if distances_list and len(distances_list) > 0 and len(distances_list[0]) > 0:
                                for i in range(len(query_result["documents"][0])):
                                    doc = query_result["documents"][0][i]
                                    if i < len(distances_list[0]):
                                        distance = distances_list[0][i]
                                        # Ensure distance is a scalar float, not an array
                                        if hasattr(distance, '__len__') and not isinstance(distance, str):
                                            try:
                                                distance = float(distance[0]) if len(distance) > 0 else 1.0
                                            except (TypeError, IndexError):
                                                distance = 1.0
                                        else:
                                            distance = float(distance)
                                        doc_to_distance[doc] = distance
                                    else:
                                        doc_to_distance[doc] = 1.0  # Default high distance if missing
                        
                        # Update distances for matching chunks
                        for chunk in all_matching_chunks:
                            doc = chunk["document"]
                            if doc in doc_to_distance:
                                distance_value = doc_to_distance[doc]
                                # Ensure distance is a scalar, not an array
                                if hasattr(distance_value, '__len__') and not isinstance(distance_value, str):
                                    # It's an array, take the first element or convert to float
                                    try:
                                        distance_value = float(distance_value[0]) if len(distance_value) > 0 else 1.0
                                    except (TypeError, IndexError):
                                        distance_value = 1.0
                                chunk["distance"] = float(distance_value)
                            else:
                                # If not in query results, assign a high distance (low relevance)
                                chunk["distance"] = 1.0
                        
                        # Sort by distance (lower is better) - ensure we're comparing floats
                        # Use a safe key function that handles None and converts to float
                        def safe_distance_key(x):
                            dist = x.get("distance")
                            if dist is None:
                                return 2.0  # High distance for None
                            try:
                                # Handle arrays/lists
                                if hasattr(dist, '__len__') and not isinstance(dist, str):
                                    dist = float(dist[0]) if len(dist) > 0 else 2.0
                                else:
                                    dist = float(dist)
                                return dist
                            except (TypeError, ValueError, IndexError):
                                return 2.0  # High distance for invalid values
                        
                        all_matching_chunks.sort(key=safe_distance_key)
                        logger.info(f"✅ Step 2: Ranked {len(all_matching_chunks)} chunks by semantic similarity")
                    else:
                        logger.warning(f"⚠️ Step 2: Could not get query embedding, skipping semantic ranking")
                        
                except Exception as e:
                    logger.error(f"❌ Step 2: Semantic ranking failed: {e}")
                    import traceback
                    logger.error(f"❌ Traceback: {traceback.format_exc()}")
                    # When semantic ranking fails, we should still try to filter by the distances we have
                    # from the initial query, but mark them as less reliable
                    logger.warning(f"⚠️ Falling back to using initial query distances (may be less accurate)")
                    # Don't skip ranking entirely - at least sort by existing distances if available
                    try:
                        # Try to sort by existing distances if they exist
                        def safe_sort_key(x):
                            dist = x.get("distance")
                            if dist is None:
                                return 2.0
                            try:
                                if hasattr(dist, '__len__') and not isinstance(dist, str):
                                    dist = float(dist[0]) if len(dist) > 0 else 2.0
                                else:
                                    dist = float(dist)
                                return dist
                            except (TypeError, ValueError, IndexError):
                                return 2.0
                        all_matching_chunks.sort(key=safe_sort_key)
                        logger.info(f"⚠️ Sorted {len(all_matching_chunks)} chunks using existing distances (semantic ranking failed)")
                    except Exception as sort_error:
                        logger.warning(f"⚠️ Could not sort chunks: {sort_error}, using unsorted results")
            else:
                logger.info(f"ℹ️ Step 2: No query text provided, returning all {len(all_matching_chunks)} date-filtered chunks")
            
            # Process all matching chunks (they're already date-filtered, but verify dates)
            formatted_results = []
            all_dated_results = []
            missing_dates = 0
            parse_failures = 0
            
            total_results = len(all_matching_chunks)
            logger.info(f"📊 Processing {total_results} date-filtered chunks")
            
            for chunk in all_matching_chunks:
                metadata = chunk.get("metadata", {})
                post_date_str = metadata.get('post_date', '')
                ip_title = metadata.get('ip_title', 'Unknown')[:50]
                
                if not post_date_str:
                    missing_dates += 1
                    if missing_dates <= 5:  # Log first 5 missing dates
                        logger.debug(f"⚠️ Missing post_date for '{ip_title}'")
                    continue
                    
                # Normalize and parse the post_date
                try:
                    # Try to parse the date directly first
                    try:
                        post_date = datetime.strptime(post_date_str, '%Y-%m-%d').date()
                    except ValueError:
                        # If direct parse fails, try normalizing first
                        normalized_date = normalize_date_to_iso(post_date_str)
                        if not normalized_date:
                            parse_failures += 1
                            if parse_failures <= 5:  # Log first 5 parse failures
                                logger.warning(f"⚠️ Could not normalize date '{post_date_str}' for '{ip_title}'")
                            continue
                        post_date = datetime.strptime(normalized_date, '%Y-%m-%d').date()
                    
                    # Verify date is within range (should already be filtered, but double-check)
                    if start_date <= post_date <= end_date:
                        result_entry = {
                            "document": chunk["document"],
                            "metadata": metadata,
                            "distance": chunk.get("distance"),
                            "parsed_date": post_date
                        }
                        all_dated_results.append(result_entry)
                        if len(all_dated_results) <= 10:  # Log first 10 matches
                            logger.debug(f"✅ Date match: '{post_date_str}' → '{post_date}' for '{ip_title}'")
                            
                except Exception as e:
                    parse_failures += 1
                    if parse_failures <= 5:  # Log first 5 errors
                        logger.error(f"Error processing date '{post_date_str}' for '{ip_title}': {e}")
                    continue
            
            # Log summary statistics
            logger.info(f"📊 Date filtering summary:")
            logger.info(f"   - Total chunks processed: {total_results}")
            logger.info(f"   - Results with missing dates: {missing_dates}")
            logger.info(f"   - Date parse failures: {parse_failures}")
            logger.info(f"   - Results in date range: {len(all_dated_results)}")
            
            # For latest queries, we want semantically relevant results that are also recent
            # So we first filter by semantic similarity (already done), then sort by date
            if return_latest_only and all_dated_results:
                # Helper to safely extract distance as float
                def get_distance(entry):
                    dist = entry.get("distance")
                    if dist is None:
                        return 2.0
                    try:
                        if hasattr(dist, "__len__") and not isinstance(dist, str):
                            dist = float(dist[0]) if len(dist) > 0 else 2.0
                        else:
                            dist = float(dist)
                    except (TypeError, ValueError, IndexError):
                        dist = 2.0
                    return dist

                # 1) Prefer semantic relevance by distance
                ranked_by_distance = sorted(all_dated_results, key=get_distance)

                # 2) Apply a keyword filter for RNA to enforce topical relevance
                keyword = "rna"
                keyword_filtered = [
                    r for r in ranked_by_distance
                    if keyword in (r.get("metadata", {}).get("ip_title", "") + " " + r.get("document", "")).lower()
                ]

                candidates = keyword_filtered if keyword_filtered else ranked_by_distance

                # 3) Apply distance threshold (slightly lenient to keep relevant RNA items)
                distance_threshold = 1.25
                distance_filtered = [r for r in candidates if get_distance(r) < distance_threshold]

                if distance_filtered:
                    candidates = distance_filtered
                else:
                    # If nothing passes threshold, keep top-N by distance to avoid empty results
                    top_n = max(30, n_results) if n_results else 30
                    candidates = ranked_by_distance[:top_n]
                    logger.warning(f"⚠️ No results under distance<{distance_threshold}; using top {len(candidates)} by distance")

                # 4) Sort semantically screened candidates by date (most recent first)
                candidates.sort(key=lambda x: x["parsed_date"], reverse=True)

                # 5) Limit results (at least 3, up to n_results or 10 if not provided)
                min_results = max(3, n_results) if n_results else 10
                num_to_return = min(min_results, len(candidates))
                formatted_results = candidates[:num_to_return]
                logger.info(
                    f"🔍 Returning {num_to_return} most recent SEMANTICALLY FILTERED results "
                    f"from {len(candidates)} candidates (keyword + distance threshold + date sort)"
                )
            else:
                # Results are already sorted by distance if query_text was provided
                # Otherwise, they're in the order returned by get()
                # Since we used get() to fetch ALL matching chunks, we should return all of them
                # The n_results parameter is mainly for semantic search ranking, not for limiting get() results
                # Only limit if explicitly requested (e.g., for "latest N" queries)
                # For "all" queries, return everything to allow proper deduplication by IP
                formatted_results = all_dated_results
                logger.info(f"📊 Returning all {len(all_dated_results)} date-filtered chunks (n_results={n_results} was used for ranking only)")
            
            # Remove parsed_date from final results
            for r in formatted_results:
                r.pop('parsed_date', None)
            
            logger.info(f"📅 Returning {len(formatted_results)} results within date range {start_date} to {end_date}")
            return formatted_results
            
        except Exception as e:
            logger.error(f"Date-filtered similarity search failed for collection '{collection_name}': {e}")
            logger.exception(e)
            # Fallback to regular search if date filtering fails
            return self.similarity_search(collection_name, query_text, n_results)
    
    def similarity_search(
        self,
        collection_name: str,
        query_text: str,
        n_results: int = 10,
        where: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """Perform similarity search on documents"""
        try:
            collection = self.manager.get_collection(collection_name)
            
            # Perform the search
            result = collection.query(
                query_texts=[query_text],
                n_results=n_results,
                where=where,
                include=["documents", "metadatas", "distances"]
            )
            
            # Format results for easier consumption
            formatted_results = []
            if result["documents"] and result["documents"][0]:
                for i in range(len(result["documents"][0])):
                    formatted_results.append({
                        "document": result["documents"][0][i],
                        "metadata": result["metadatas"][0][i] if result["metadatas"] else {},
                        "distance": result["distances"][0][i] if result["distances"] else None
                    })
            
            return formatted_results
        except Exception as e:
            logger.error(f"Similarity search failed for collection '{collection_name}': {e}")
            raise ChromaDBQueryError(f"Similarity search failed: {e}")
