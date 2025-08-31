"""
Followup Handler Module for ATRP Webapp
Handles intelligent citation-based follow-up queries
"""

from typing import List, Optional
from datetime import datetime
from .citation_extractor import CitationExtractor
from .ai_integration import AIAnalyzer
from .enhanced_document_search import EnhancedDocumentSearcher

class FollowupHandler:
    """Handles intelligent follow-up queries with citation-based search"""
    
    def __init__(self, enhanced_searcher: EnhancedDocumentSearcher):
        self.enhanced_searcher = enhanced_searcher
        self.citation_extractor = CitationExtractor()
        self.ai_analyzer = AIAnalyzer()
        self.search_results_history = []
    
    def handle_followup_query(self, user_input: str, search_history: List[dict]) -> str:
        """Handle follow-up queries using intelligent AI-powered analysis"""
        print("💭 Using AI to analyze and enhance follow-up question...")
        
        # Update search history
        self.search_results_history = search_history
        
        # Check if we have previous search results
        if not self.search_results_history:
            return "No previous context available. Please start with a new search."
        
        # Get the most recent search with all detailed content
        latest_result = self.search_results_history[-1]
        raw_search_content = latest_result.get('result', '')
        original_query = latest_result.get('original_query', latest_result.get('query', ''))
        
        # Check if this contains "DETAILED SEARCH RESULTS" which means it's combined content
        if "--- DETAILED SEARCH RESULTS ---" in raw_search_content:
            # Extract just the detailed search results part (the raw DocumentationSearcher output)
            parts = raw_search_content.split("--- DETAILED SEARCH RESULTS ---")
            if len(parts) > 1:
                raw_search_content = parts[1].strip()
        
        # NEW APPROACH: Use AI to preprocess and understand the follow-up query
        print("🧠 Preprocessing follow-up query with AI intelligence...")
        
        # Create context from original query and results
        context_summary = f"Previous search: '{original_query}'\nKey findings: {raw_search_content[:1500]}"
        
        # Step 1: Use AI to analyze and enhance the query
        query_analysis = self.ai_analyzer.preprocess_followup_query(user_input, context_summary)
        
        enhanced_query = query_analysis.get('enhanced_query', user_input)
        intent = query_analysis.get('intent', 'basic_search')
        search_strategy = query_analysis.get('search_strategy', 'keyword_match')
        
        print(f"🎯 AI Analysis: Intent='{intent}', Strategy='{search_strategy}'")
        print(f"🔍 Enhanced Query: '{enhanced_query}'")
        
        # Step 2: Try intelligent context search first (works directly on previous results)
        print("🔍 Searching previous results with AI guidance...")
        
        ai_result = self.ai_analyzer.intelligent_context_search(query_analysis, raw_search_content)
        
        # Check if AI found comprehensive information (improved quality detection)
        if ai_result and len(ai_result) > 100:
            if self._is_answer_comprehensive_improved(ai_result):
                print("✅ AI found comprehensive answer in previous context")
                return ai_result
            else:
                print("⚠️ AI found partial information, will try citation-based fallback...")
        else:
            print("❌ No useful AI response from context search")
        
        # Step 3: If context search didn't find enough, try citation-based approach with enhanced query
        if ai_result:
            print("⚠️ AI response appears incomplete or vague, triggering citation-based fallback...")
        else:
            print("❌ No AI response from context search, triggering citation-based fallback...")
        print("🔍 Trying citation-based approach with enhanced query...")
        
        # Find relevant section using enhanced query
        relevant_section = self.citation_extractor.find_relevant_section_in_response(enhanced_query, raw_search_content)
        
        if relevant_section:
            print(f"🎯 Found relevant section for enhanced query")
            section_citations = self.citation_extractor.extract_citations_from_section(relevant_section)
            
            if section_citations:
                print(f"📋 Found {len(section_citations)} specific citations")
                unique_references = section_citations
            else:
                # Try with key entities from AI analysis
                key_entities = query_analysis.get('key_entities', [])
                if key_entities:
                    print(f"🔍 Searching for citations related to key entities: {key_entities}")
                    entity_citations = []
                    for entity in key_entities[:3]:  # Limit to top 3 entities
                        entity_section = self.citation_extractor.find_relevant_section_in_response(entity, raw_search_content)
                        if entity_section:
                            entity_citations.extend(self.citation_extractor.extract_citations_from_section(entity_section))
                    unique_references = entity_citations if entity_citations else self.citation_extractor.extract_general_citations(raw_search_content)
                else:
                    unique_references = self.citation_extractor.extract_general_citations(raw_search_content)
        else:
            print("⚠️ No specific section found, using general citations")
            unique_references = self.citation_extractor.extract_general_citations(raw_search_content)
        
        # Clean up references
        cleaned_references = []
        seen = set()
        for ref in unique_references:
            clean_ref = ref.strip().strip('.,):')
            if clean_ref not in seen and len(clean_ref) > 5:
                cleaned_references.append(clean_ref)
                seen.add(clean_ref)
        
        unique_references = cleaned_references
        print(f"📚 Will browse {len(unique_references)} targeted documents")
        
        if unique_references:
            return self._browse_and_analyze_documents_enhanced(query_analysis, unique_references, raw_search_content)
        else:
            return self._analyze_without_citations_enhanced(query_analysis, raw_search_content)
    
    def _browse_and_analyze_documents(self, user_input: str, citations: List[str], raw_content: str) -> str:
        """Browse specific cited documents and analyze content"""
        detailed_content = []
        
        # Ensure corpus is loaded before browsing
        if self.search_results_history:
            last_search = self.search_results_history[-1]
            last_libraries = last_search.get('libraries', '2024_research_corpus')
            if not self.enhanced_searcher.ensure_corpus_loaded(last_libraries):
                print("⚠️ Could not ensure corpus is loaded")
        
        for doc_path in citations[:5]:  # Browse the targeted documents
            print(f"📖 Browsing: {doc_path.split('/')[-1]}")
            
            doc_content = self.enhanced_searcher.browse_document_enhanced(doc_path)
            if doc_content:
                detailed_content.append(doc_content)
                print(f"✅ Successfully browsed: {doc_path.split('/')[-1]}")
            else:
                print(f"⚠️ Could not browse {doc_path}")
        
        if detailed_content:
            # Now use this detailed content to answer the follow-up question
            combined_detailed_content = "\n\n".join(detailed_content)
            
            print("🤖 Analyzing detailed technical content with AI...")
            
            # Use AI to analyze the technical content
            response = self.ai_analyzer.analyze_technical_content(user_input, combined_detailed_content)
            
            if response and "not found" not in response.lower():
                return response
            
            # If AI analysis didn't find much, try manual analysis
            print("🔍 Manually searching through detailed technical content...")
            return self.ai_analyzer._fallback_analysis(user_input, combined_detailed_content)
        
        else:
            return self._provide_debug_info(user_input, raw_content)
    
    def _analyze_without_citations(self, user_input: str, raw_content: str) -> str:
        """Analyze content when no specific citations are found"""
        print("📝 No specific document references found, using enhanced content analysis...")
        
        # Use AI to analyze the search results directly
        response = self.ai_analyzer.analyze_search_results(user_input, raw_content)
        
        if response and len(response) > 50:
            return response
        
        # Final fallback - manual keyword search
        return self.ai_analyzer.answer_followup_question(user_input, raw_content)
    
    def _provide_debug_info(self, user_input: str, raw_content: str) -> str:
        """Provide debug information when document browsing fails"""
        debug_info = ""
        
        if hasattr(self.enhanced_searcher.docs_searcher, 'current') and \
           self.enhanced_searcher.docs_searcher.current and \
           hasattr(self.enhanced_searcher.docs_searcher.current, 'doc_paths'):
            
            # Analyze corpus for relevant documents
            question_keywords = self.citation_extractor.extract_search_keywords(user_input)
            
            # Find potentially relevant documents in corpus
            relevant_docs = []
            for doc_path in self.enhanced_searcher.docs_searcher.current.doc_paths:
                doc_filename = doc_path.split('/')[-1].lower()
                # Check if document might contain relevant information
                if any(keyword.lower() in doc_filename for keyword in question_keywords):
                    relevant_docs.append(doc_path)
            
            if relevant_docs:
                debug_info = f"\n\nI found {len(relevant_docs)} potentially relevant documents that might contain this information:"
                for doc in relevant_docs[:5]:  # Show top 5
                    debug_info += f"\n  • {doc.split('/')[-1]}"
                
                debug_info += f"\n\nSuggestion: Try a new search with more specific keywords to find the detailed information you're looking for."
            else:
                available_docs = self.enhanced_searcher.docs_searcher.current.doc_paths[:10]  # Show first 10
                debug_info = f"\n\nI searched through {len(self.enhanced_searcher.docs_searcher.current.doc_paths)} available documents. Here are some examples:"
                debug_info += "\n" + "\n".join([f"  • {doc.split('/')[-1]}" for doc in available_docs])
                if len(self.enhanced_searcher.docs_searcher.current.doc_paths) > 10:
                    debug_info += f"\n  ... and {len(self.enhanced_searcher.docs_searcher.current.doc_paths) - 10} more documents"
        
        # Try alternative approach - search the raw content more thoroughly
        print("🔍 Searching through available content for technical details...")
        
        response = self.ai_analyzer.analyze_search_results(user_input, raw_content)
        
        if response:
            return response + debug_info
        
        return f"Could not access the referenced documents for detailed technical information about '{user_input}'. You may want to try a new search with more specific keywords.{debug_info}"
    
    def _browse_and_analyze_documents_enhanced(self, query_analysis: dict, citations: List[str], raw_content: str) -> str:
        """Browse specific cited documents and analyze content using AI-enhanced approach"""
        detailed_content = []
        enhanced_query = query_analysis.get('enhanced_query', '')
        search_strategy = query_analysis.get('search_strategy', 'keyword_match')
        
        # Ensure corpus is loaded before browsing
        if self.search_results_history:
            last_search = self.search_results_history[-1]
            last_libraries = last_search.get('libraries', '2024_research_corpus')
            if not self.enhanced_searcher.ensure_corpus_loaded(last_libraries):
                print("⚠️ Could not ensure corpus is loaded")
        
        for doc_path in citations[:5]:  # Browse the targeted documents
            print(f"📖 Browsing: {doc_path.split('/')[-1]}")
            
            doc_content = self.enhanced_searcher.browse_document_enhanced(doc_path)
            
            # Debug what we're getting back
            if doc_content:
                print(f"✅ Got content length: {len(doc_content)}")
                print(f"✅ Content preview: {doc_content[:200]}...")
                if "Error processing document" in doc_content:
                    print(f"❌ Document browsing returned error: {doc_content}")
                else:
                    detailed_content.append(doc_content)
                    print(f"✅ Successfully browsed: {doc_path.split('/')[-1]}")
            else:
                print(f"⚠️ Could not browse {doc_path} - returned None")
        
        if detailed_content:
            # Now use the enhanced AI analysis with query preprocessing
            combined_detailed_content = "\n\n".join(detailed_content)
            
            print(f"🤖 Analyzing detailed content with AI strategy: {search_strategy}")
            
            # Use the intelligent context search on the detailed content
            response = self.ai_analyzer.intelligent_context_search(query_analysis, combined_detailed_content)
            
            if response and "not found" not in response.lower() and len(response) > 100:
                return response
            
            # If AI analysis didn't find much, try the original technical content analysis
            print("🔍 Trying technical content analysis as fallback...")
            return self.ai_analyzer.analyze_technical_content(enhanced_query, combined_detailed_content)
        
        else:
            return self._provide_debug_info_enhanced(query_analysis, raw_content)
    
    def _analyze_without_citations_enhanced(self, query_analysis: dict, raw_content: str) -> str:
        """Analyze content when no specific citations are found, using AI-enhanced approach"""
        enhanced_query = query_analysis.get('enhanced_query', '')
        search_strategy = query_analysis.get('search_strategy', 'keyword_match')
        
        print(f"📝 No specific citations found, using enhanced AI analysis with {search_strategy} strategy...")
        
        # Try the intelligent context search
        response = self.ai_analyzer.intelligent_context_search(query_analysis, raw_content)
        
        if response and len(response) > 50:
            return response
        
        # Fallback to traditional analysis with enhanced query
        return self.ai_analyzer.analyze_search_results(enhanced_query, raw_content)
    
    def _provide_debug_info_enhanced(self, query_analysis: dict, raw_content: str) -> str:
        """Provide enhanced debug information when document browsing fails"""
        enhanced_query = query_analysis.get('enhanced_query', '')
        key_entities = query_analysis.get('key_entities', [])
        
        debug_info = ""
        
        if hasattr(self.enhanced_searcher.docs_searcher, 'current') and \
           self.enhanced_searcher.docs_searcher.current and \
           hasattr(self.enhanced_searcher.docs_searcher.current, 'doc_paths'):
            
            # Analyze corpus for relevant documents using key entities
            search_terms = key_entities + enhanced_query.split()
            question_keywords = [term for term in search_terms if len(term) > 2]
            
            # Find potentially relevant documents in corpus
            relevant_docs = []
            for doc_path in self.enhanced_searcher.docs_searcher.current.doc_paths:
                doc_filename = doc_path.split('/')[-1].lower()
                # Check if document might contain relevant information
                if any(keyword.lower() in doc_filename for keyword in question_keywords):
                    relevant_docs.append(doc_path)
            
            if relevant_docs:
                debug_info = f"\n\nI found {len(relevant_docs)} potentially relevant documents related to: {', '.join(key_entities)}"
                for doc in relevant_docs[:5]:  # Show top 5
                    debug_info += f"\n  • {doc.split('/')[-1]}"
                
                debug_info += f"\n\nSuggestion: Try a new search with these specific terms: {', '.join(key_entities[:3])}"
            else:
                available_docs = self.enhanced_searcher.docs_searcher.current.doc_paths[:10]  # Show first 10
                debug_info = f"\n\nI searched through {len(self.enhanced_searcher.docs_searcher.current.doc_paths)} available documents but couldn't find the specific information you're looking for."
        
        # Try final intelligent analysis of available content
        print("🔍 Attempting final intelligent analysis of available content...")
        
        response = self.ai_analyzer.intelligent_context_search(query_analysis, raw_content)
        
        if response:
            return response + debug_info
        
        return f"Could not find detailed information about '{enhanced_query}'. The AI analysis suggests this information might require accessing additional documents or a new search with terms: {', '.join(key_entities[:3])}.{debug_info}"
    
    def _is_answer_comprehensive_improved(self, ai_result: str) -> bool:
        """
        Improved quality detection that's less strict but still identifies truly inadequate answers
        """
        answer_lower = ai_result.lower()
        
        # Strong indicators of truly inadequate answers
        critical_gaps = [
            "no specific information",
            "no details about", 
            "no information about",
            "couldn't find",
            "does not provide any specific",
            "lacks specific details",
            "insufficient information",
            "limited information about",
            "i searched through"  # Manual search fallback indicator
        ]
        
        # If answer has critical gaps, it's incomplete
        if any(gap in answer_lower for gap in critical_gaps):
            return False
            
        # Positive indicators of useful information
        useful_indicators = [
            "temperature", "°c", "celsius",
            "conversion", "dispersity", "molecular weight",
            "concentration", "ppm", "ppb", "mol%",
            "reaction time", "minutes", "hours",
            "catalyst", "initiator", "monomer",
            "results show", "achieved", "obtained",
            "conditions:", "parameters:", "procedure:",
            "experimental", "synthesis", "polymerization"
        ]
        
        # Count useful indicators
        useful_count = sum(1 for indicator in useful_indicators if indicator in answer_lower)
        
        # If answer has multiple useful technical details, consider it comprehensive
        if useful_count >= 3:
            return True
            
        # If answer is long and has some technical content, it's probably useful
        if len(ai_result) > 300 and useful_count >= 1:
            return True
            
        return False
    
    def _is_answer_comprehensive(self, ai_result: str) -> bool:
        """
        Determine if an AI answer is comprehensive or incomplete/vague.
        Returns False if the answer indicates missing information, even if it's long.
        """
        answer_lower = ai_result.lower()
        
        # Phrases that indicate incomplete/insufficient information
        incomplete_indicators = [
            "does not specify",
            "does not identify", 
            "does not mention",
            "does not provide",
            "does not include",
            "details are missing",
            "information is missing",
            "no specific information",
            "no details about",
            "no information about",
            "doesn't specify",
            "doesn't identify", 
            "doesn't mention",
            "doesn't provide",
            "doesn't include",
            "not discussed in the context of",
            "not mentioned in relation to",
            "not specified for",
            "no data on",
            "no results for",
            "what details are missing",
            "what was found:",
            "what is missing:",
            "however, the document does not",
            "but does not specify",
            "but doesn't specify",
            "but no specific",
            "unfortunately, no",
            "limited information about",
            "insufficient information",
            "lacks specific details"
        ]
        
        # Phrases that suggest the answer is referring to what's NOT available
        negative_indicators = [
            "are discussed in the context of",  # Often followed by "not iron-based"
            "all specific examples",  # Often about other systems, not the requested one
            "the mentioned",  # Often referring to what was mentioned elsewhere
            "in contrast",  # Often comparing to what's available vs what's not
        ]
        
        # Check for explicit incomplete information indicators
        for indicator in incomplete_indicators:
            if indicator in answer_lower:
                # print(f"🔍 Detected incomplete answer indicator: '{indicator}'")
                return False
        
        # Check for patterns where AI explains what's available elsewhere but not for the query
        for indicator in negative_indicators:
            if indicator in answer_lower:
                # Look for context that suggests this is about missing information
                if any(word in answer_lower for word in ["not", "but", "however", "instead", "only"]):
                    # print(f"🔍 Detected pattern suggesting incomplete answer: '{indicator}' with negation context")
                    return False
        
        # Additional heuristic: If the answer contains structured sections about what's missing
        if "what was found:" in answer_lower and "what details are missing:" in answer_lower:
            # print("🔍 Detected structured incomplete answer format")
            return False
            
        # Additional heuristic: If the answer talks more about what's NOT available than what IS
        not_available_count = answer_lower.count("not ") + answer_lower.count("no ") + answer_lower.count("does not") + answer_lower.count("doesn't")
        total_words = len(answer_lower.split())
        
        if total_words > 50 and not_available_count > total_words * 0.05:  # More than 5% negative words
            # print(f"🔍 High ratio of negative indicators: {not_available_count}/{total_words} = {not_available_count/total_words:.2%}")
            return False
        
        return True
