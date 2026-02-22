#!/usr/bin/env python3
"""
Natural Language Query Testing for ScienceBridge ChromaDB
Tests various types of queries to validate search functionality
"""

import sys
import os
import logging
from datetime import datetime

# Add current directory to path for local imports
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from client import ChromaDBManager
from operations import ChromaDBOperations
from enhanced_text_processor import EnhancedTextProcessor

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

class NaturalQueryTester:
    """Test natural language queries against ChromaDB"""
    
    def __init__(self):
        self.client_manager = ChromaDBManager()
        self.operations = ChromaDBOperations(self.client_manager)
        self.collection_name = 'technology_opportunities'
        
    def test_basic_queries(self):
        """Test basic, straightforward queries"""
        logger.info("🧪 Testing Basic Queries...")
        
        basic_queries = [
            "machine learning",
            "cancer treatment",
            "medical device",
            "biotechnology",
            "artificial intelligence",
            "drug discovery",
            "nanotechnology",
            "renewable energy"
        ]
        
        for query in basic_queries:
            self._test_single_query(query, "Basic")
    
    def test_complex_queries(self):
        """Test complex, multi-concept queries"""
        logger.info("🧪 Testing Complex Queries...")
        
        complex_queries = [
            "machine learning for medical diagnosis",
            "cancer immunotherapy with nanotechnology",
            "renewable energy storage systems",
            "biotechnology for environmental cleanup",
            "artificial intelligence in drug discovery",
            "medical devices for remote monitoring",
            "sustainable materials for construction",
            "precision medicine for personalized treatment"
        ]
        
        for query in complex_queries:
            self._test_single_query(query, "Complex")
    
    def test_synonym_queries(self):
        """Test queries with synonyms and related terms"""
        logger.info("🧪 Testing Synonym Queries...")
        
        synonym_groups = [
            ["cancer", "oncology", "tumor", "malignant"],
            ["machine learning", "ML", "artificial intelligence", "AI", "deep learning"],
            ["medical device", "medical equipment", "healthcare technology", "biomedical device"],
            ["biotechnology", "biotech", "biological technology", "genetic engineering"],
            ["drug discovery", "pharmaceutical development", "medication research", "therapeutic development"]
        ]
        
        for group in synonym_groups:
            logger.info(f"  Testing synonym group: {', '.join(group)}")
            for term in group:
                self._test_single_query(term, "Synonym", show_results=False)
            logger.info("")
    
    def test_technical_queries(self):
        """Test technical and scientific queries"""
        logger.info("🧪 Testing Technical Queries...")
        
        technical_queries = [
            "CRISPR gene editing",
            "quantum computing applications",
            "blockchain in healthcare",
            "IoT medical devices",
            "5G network technology",
            "autonomous vehicles",
            "virtual reality therapy",
            "augmented reality surgery"
        ]
        
        for query in technical_queries:
            self._test_single_query(query, "Technical")
    
    def test_industry_specific_queries(self):
        """Test industry-specific terminology"""
        logger.info("🧪 Testing Industry-Specific Queries...")
        
        industry_queries = [
            "pharmaceutical manufacturing",
            "medical device regulatory compliance",
            "biotech startup funding",
            "university technology transfer",
            "intellectual property licensing",
            "clinical trial management",
            "FDA approval process",
            "patent portfolio management"
        ]
        
        for query in industry_queries:
            self._test_single_query(query, "Industry")
    
    def test_edge_case_queries(self):
        """Test edge cases and unusual queries"""
        logger.info("🧪 Testing Edge Case Queries...")
        
        edge_case_queries = [
            "very specific nanotechnology for cancer treatment",
            "machine learning algorithms that nobody has thought of",
            "revolutionary breakthrough in renewable energy",
            "completely new approach to drug discovery",
            "unprecedented medical device innovation",
            "groundbreaking biotechnology research",
            "never-before-seen artificial intelligence application",
            "innovative solution for climate change"
        ]
        
        for query in edge_case_queries:
            self._test_single_query(query, "Edge Case")
    
    def test_negative_queries(self):
        """Test queries that should return few or no results"""
        logger.info("🧪 Testing Negative Queries...")
        
        negative_queries = [
            "time travel technology",
            "teleportation devices",
            "invisible cloaking",
            "perpetual motion machines",
            "flying cars from 1950s",
            "robot butlers",
            "mind reading devices",
            "telepathic communication"
        ]
        
        for query in negative_queries:
            self._test_single_query(query, "Negative")
    
    def test_query_variations(self):
        """Test different ways of asking the same question"""
        logger.info("🧪 Testing Query Variations...")
        
        base_query = "cancer treatment"
        variations = [
            "How to treat cancer?",
            "What are cancer treatments?",
            "Cancer treatment methods",
            "Treating cancer with technology",
            "Cancer therapy options",
            "Innovative cancer treatments",
            "New approaches to cancer treatment",
            "Cancer treatment research"
        ]
        
        logger.info(f"  Base query: '{base_query}'")
        for variation in variations:
            self._test_single_query(variation, "Variation", show_results=False)
        logger.info("")
    
    def _test_single_query(self, query, query_type, show_results=True):
        """Test a single query and display results"""
        try:
            logger.info(f"  🔍 [{query_type}] Query: '{query}'")
            
            # Perform the search
            results = self.operations.similarity_search(
                collection_name=self.collection_name,
                query_text=query,
                n_results=3
            )
            
            if results and len(results) > 0:
                logger.info(f"    ✅ Found {len(results)} results")
                if show_results:
                    for i, result in enumerate(results, 1):
                        distance = result.get('distance', 'N/A')
                        metadata = result.get('metadata', {})
                        ip_title = metadata.get('ip_title', 'Unknown')
                        university = metadata.get('university', 'Unknown')
                        
                        logger.info(f"      {i}. Distance: {distance:.4f}")
                        logger.info(f"         IP: {ip_title[:80]}...")
                        logger.info(f"         University: {university}")
                        logger.info("")
            else:
                logger.info(f"    ⚠️  No results found")
                
        except Exception as e:
            logger.error(f"    ❌ Error testing query '{query}': {str(e)}")
    
    def run_all_tests(self):
        """Run all test categories"""
        logger.info("🚀 Starting Natural Language Query Testing...")
        logger.info("=" * 60)
        
        start_time = datetime.now()
        
        try:
            # Test all categories
            self.test_basic_queries()
            logger.info("")
            
            self.test_complex_queries()
            logger.info("")
            
            self.test_synonym_queries()
            logger.info("")
            
            self.test_technical_queries()
            logger.info("")
            
            self.test_industry_specific_queries()
            logger.info("")
            
            self.test_edge_case_queries()
            logger.info("")
            
            self.test_negative_queries()
            logger.info("")
            
            self.test_query_variations()
            logger.info("")
            
            end_time = datetime.now()
            duration = end_time - start_time
            
            logger.info("🎉 All tests completed successfully!")
            logger.info(f"⏱️  Total testing time: {duration}")
            logger.info("=" * 60)
            
        except Exception as e:
            logger.error(f"❌ Testing failed: {str(e)}")
            raise

def main():
    """Main function to run the tests"""
    try:
        tester = NaturalQueryTester()
        tester.run_all_tests()
        
    except KeyboardInterrupt:
        logger.info("🛑 Testing interrupted by user")
    except Exception as e:
        logger.error(f"💥 Testing failed with error: {str(e)}")
        sys.exit(1)

if __name__ == "__main__":
    main()
