"""
Enhanced Document Search Module for ATRP Webapp
Integrates improved functionality from modular_atrp_search while maintaining webapp compatibility
"""

from typing import Optional
import re
import os
import sys
import numpy as np
from pathlib import Path

# Add ATRP_Databank to path for imports
atrp_databank_path = os.path.join(os.path.dirname(__file__), '..', '..', 'ATRP_Databank')
sys.path.append(atrp_databank_path)

try:
    from documentation_searcher_with_apikey import DocumentationSearcher, get_available_corpus_names
    from almond.tools.search.docs_config import docs_config
    DOCS_AVAILABLE = True
except ImportError as e:
    print(f"Warning: Document searcher not available: {e}")
    DocumentationSearcher = None
    docs_config = None
    DOCS_AVAILABLE = False

class EnhancedDocumentSearcher:
    """Enhanced document search functionality with improved corpus management and browsing"""
    
    def __init__(self):
        self.pinned_libraries = None
        self.docs_searcher = None
        
        if DOCS_AVAILABLE:
            try:
                self.docs_searcher = DocumentationSearcher(config=docs_config)
                print("✅ Enhanced document search system initialized")
            except Exception as e:
                print(f"❌ Failed to initialize enhanced document search: {e}")
                raise
        else:
            raise ImportError("DocumentationSearcher not available")
    
    def search_documents_enhanced(self, query: str, libraries: str) -> str:
        """Enhanced document search with better content retrieval"""
        try:
            # Set the library before searching
            self.docs_searcher.library = libraries
            
            # Use the run method for comprehensive search
            result = self.docs_searcher.run(query=query, library=libraries)
            
            if not result or "No library specified" in result:
                return f"No results found for '{query}' in the available documents."
            
            # Check if result contains document paths for browsing
            if "path to document" in result:
                doc_paths = re.findall(r'path to document.*?: (.*?)(?:\n|$)', result)
                
                if doc_paths:
                    # Build comprehensive result with full content
                    full_content = []
                    full_content.append(f"Search Results for '{query}' in {libraries}:")
                    full_content.append("=" * 80)
                    
                    for i, doc_path in enumerate(doc_paths[:3]):  # Limit to first 3 documents
                        full_content.append(f"\nDocument {i+1}: {doc_path}")
                        full_content.append("-" * 60)
                        
                        try:
                            # Use enhanced browsing method
                            doc_content = self.browse_document_enhanced(doc_path.strip())
                            
                            if doc_content:
                                full_content.append("📋 FULL DOCUMENT CONTENT:")
                                full_content.append(doc_content)
                            else:
                                full_content.append("📋 DOCUMENT SUMMARY:")
                                full_content.append(f"Could not retrieve full content for: {doc_path}")
                        except Exception as e:
                            full_content.append("📋 DOCUMENT SUMMARY:")
                            full_content.append(f"Error retrieving content: {str(e)}")
                        
                        full_content.append("=" * 80)
                    
                    assembled = "\n".join(full_content)
                    return assembled
            
            # Check for malformed responses
            if self._is_malformed_response(result):
                return f"Search completed but received malformed response. Please try a different query or use follow-up questions."
            
            return result
            
        except Exception as e:
            return f"Error in enhanced document search: {e}"
    
    def browse_document_enhanced(self, doc_path: str) -> Optional[str]:
        """Enhanced document browsing with multiple fallback strategies"""
        try:
            # Clean up the path
            clean_path = doc_path.strip()
            
            # Strategy 1: Try exact path
            try:
                doc_content = self.docs_searcher.browse(clean_path)
                if doc_content and "not found in the loaded corpus" not in str(doc_content):
                    return self._process_document_content(doc_content, clean_path)
            except Exception as e:
                print(f"🔍 Exact path failed for {clean_path}: {e}")
            
            # Strategy 2: Handle partial filenames and extract actual filename
            if "Table" in clean_path or " from " in clean_path:
                # Extract the actual filename from expressions like "Table 2 from AJ-MR#29-2024-05-04_annotations.txt"
                if " from " in clean_path:
                    actual_filename = clean_path.split(" from ")[-1]
                else:
                    actual_filename = clean_path.split('/')[-1]
            else:
                actual_filename = clean_path.split('/')[-1]
            
            # Strategy 3: Smart path matching with corpus documents
            try:
                if hasattr(self.docs_searcher, 'current') and self.docs_searcher.current:
                    matches_found = []
                    
                    for stored_path in self.docs_searcher.current.doc_paths:
                        # Multiple matching strategies
                        if (actual_filename in stored_path or 
                            stored_path.endswith(actual_filename) or
                            actual_filename.replace('_annotations.txt', '') in stored_path or
                            any(part in stored_path for part in actual_filename.split('-') if len(part) > 3)):
                            matches_found.append(stored_path)
                    
                    print(f"🔍 Found {len(matches_found)} path matches for '{actual_filename}'")
                    
                    if matches_found:
                        # Try the first match
                        match_path = matches_found[0]
                        print(f"🎯 Trying to browse: {match_path}")
                        doc_content = self.docs_searcher.browse(match_path)
                        if doc_content and "not found in the loaded corpus" not in str(doc_content):
                            return self._process_document_content(doc_content, match_path)
                    else:
                        print(f"❌ No matches found for '{actual_filename}' in corpus")
                        # List a few available documents for debugging
                        if len(self.docs_searcher.current.doc_paths) > 0:
                            sample_docs = list(self.docs_searcher.current.doc_paths)[:3]
                            print(f"📋 Sample available docs: {sample_docs}")
            except Exception as e:
                print(f"🔍 Path matching failed: {e}")
            
            # Strategy 3: Try partial path matching
            path_parts = doc_path.replace('\\', '/').split('/')
            search_parts = []
            for part in path_parts:
                if any(char in part for char in ['-', '_']) and len(part) > 8:
                    search_parts.append(part.replace('.txt', '').replace('_annotations', '').replace('_output', ''))
            
            if search_parts:
                try:
                    if hasattr(self.docs_searcher, 'current') and self.docs_searcher.current:
                        for search_part in search_parts:
                            matches_found = []
                            for stored_path in self.docs_searcher.current.doc_paths:
                                if search_part in stored_path:
                                    matches_found.append(stored_path)
                            
                            if matches_found:
                                for match_path in matches_found[:1]:  # Try first match
                                    doc_content = self.docs_searcher.browse(match_path)
                                    if doc_content and "not found in the loaded corpus" not in str(doc_content):
                                        return self._process_document_content(doc_content, match_path)
                except Exception:
                    pass
            
            return None
            
        except Exception as e:
            print(f"⚠️ Could not browse {doc_path}: {e}")
            return None
    
    def _process_document_content(self, doc_content, doc_path: str) -> str:
        """Process document content from browsing"""
        if isinstance(doc_content, list):
            # Extract text parts from the browsed content
            text_parts = [p.get('text', '') for p in doc_content if isinstance(p, dict) and p.get('type') == 'text']
            doc_text = "\n".join(text_parts)
        else:
            doc_text = str(doc_content)
        
        if doc_text and len(doc_text.strip()) > 10:  # Valid content
            return f"=== FROM: {doc_path} ===\n{doc_text}"
        
        return None
    
    def _is_malformed_response(self, response: str) -> bool:
        """Check if response appears to be malformed garbage"""
        if not response or len(response) < 100:
            return False
        
        # Don't flag legitimate table or structured responses
        if any(indicator in response.lower() for indicator in ['table format', '| ', '|---', 'summary', 'atrp', 'reaction']):
            return False
        
        # Check for extremely repetitive content (same character repeated)
        unique_chars = len(set(response))
        total_chars = len(response)
        
        # Only flag responses that are truly garbage (very few unique chars)
        if total_chars > 50000 and unique_chars < 50:  # Much stricter threshold
            # Additional check: if it's mostly the same character repeated
            most_common_char = max(set(response), key=response.count)
            if response.count(most_common_char) / total_chars > 0.8:  # 80% same character
                return True
        
        return False
    
    def suggest_libraries_enhanced(self, query: str, year_preference: str = None) -> str:
        """Enhanced library suggestion with better year and topic detection"""
        query_lower = query.lower()
        
        # PRIORITY 1: If year is explicitly provided (from webapp dropdown), use it
        if year_preference:
            year_mapping = {
                '2024': '2024_research_corpus',
                '2023': '2023_research_corpus', 
                '2022': '2022_research_corpus',  # Use standard naming
                '2021': '2021_research_corpus',
                '2020': '2020_research_corpus',
                '2019': '2019_research_corpus',
                '2018': '2018_research_corpus',
                '2017': '2017_research_corpus',
                '2016': '2016_research_corpus',
                '2015': '2015_research_corpus',
                '1999': '1999_research_corpus'
            }
            if year_preference in year_mapping:
                return year_mapping[year_preference]
        
        # PRIORITY 2: Check for specific years in query text
        if '2024' in query_lower:
            return "2024_research_corpus"
        elif '2023' in query_lower:
            return "2023_research_corpus"
        elif '2022' in query_lower:
            return "2022_research_corpus"
        elif '2021' in query_lower:
            return "2021_research_corpus"
        elif '2020' in query_lower:
            return "2020_research_corpus"
        elif '2019' in query_lower:
            return "2019_research_corpus"
        elif '2018' in query_lower:
            return "2018_research_corpus"
        elif '2017' in query_lower:
            return "2017_research_corpus"
        elif '2016' in query_lower:
            return "2016_research_corpus"
        elif '2015' in query_lower:
            return "2015_research_corpus"
        elif '1999' in query_lower:
            return "1999_research_corpus"
        
        # PRIORITY 3: Check for specific researchers (only if no year mentioned)
        if any(researcher in query_lower for researcher in ['hc', 'h.c.', 'h.c', 'h.c.']):
            # For HC queries without specific year, prioritize recent work
            return "2024_research_corpus"  # Use standard corpus instead of hc_new_24_corpus
        elif any(researcher in query_lower for researcher in ['il', 'i.l.', 'i.l']):
            return "2024_research_corpus"
        
        # PRIORITY 4: For ATRP topics, still use 2024_research_corpus as default
        # Avoid problematic ATRP_2024_categories corpus
        if any(term in query_lower for term in ['polymer', 'monomer', 'catalyst', 'reaction', 'atrp']):
            return "2024_research_corpus"
        elif any(term in query_lower for term in ['protein', 'enzyme', 'dna', 'gene']):
            return "2024_research_corpus"
        elif any(term in query_lower for term in ['askcos', 'synthesis']):
            return "2024_research_corpus"  # Use standard corpus for now
        
        # Default to most recent research corpus
        return "2024_research_corpus"
    
    def extract_search_query_enhanced(self, user_input: str) -> str:
        """Enhanced search query extraction"""
        # Remove common conversational phrases
        phrases_to_remove = [
            "what has", "tell me about", "search for", "find", "look for",
            "what is", "who is", "when did", "where is"
        ]
        
        query = user_input.lower()
        for phrase in phrases_to_remove:
            query = query.replace(phrase, "").strip()
        
        return query if query else user_input
    
    def ensure_corpus_loaded(self, libraries: str) -> bool:
        """Ensure corpus is loaded before browsing"""
        if not hasattr(self.docs_searcher, 'current') or not self.docs_searcher.current:
            try:
                print(f"🔄 Reloading corpus: {libraries}")
                # Load the corpus by doing a minimal search
                self.docs_searcher.library = libraries
                temp_result = self.docs_searcher.run(query="test", library=libraries)
                return True
            except Exception as e:
                print(f"⚠️ Could not reload corpus: {e}")
                return False
        return True
