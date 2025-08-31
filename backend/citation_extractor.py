"""
Citation Extractor Module for ATRP Webapp
Extracts and processes citations from search results for follow-up queries
"""

import re
from typing import List

class CitationExtractor:
    """Handles citation extraction and processing for follow-up queries"""
    
    def __init__(self):
        pass
    
    def find_relevant_section_in_response(self, followup_query: str, response_text: str) -> str:
        """Find the section in the response most relevant to the follow-up query"""
        try:
            # Extract key terms from the follow-up query
            keywords = self.extract_search_keywords(followup_query)
            
            # Split response into sections (by headers, bullet points, or paragraphs)
            sections = self._split_response_into_sections(response_text)
            
            # Score each section based on keyword relevance
            best_section = ""
            best_score = 0
            
            for section in sections:
                score = self._score_section_relevance(section, keywords)
                if score > best_score:
                    best_score = score
                    best_section = section
            
            # Return the best section if it meets minimum relevance threshold
            if best_score >= 2:  # At least 2 keyword matches
                return best_section
            
            return ""
            
        except Exception as e:
            print(f"Error finding relevant section: {e}")
            return ""
    
    def extract_citations_from_section(self, section_text: str) -> List[str]:
        """Extract citations specifically from a relevant section"""
        citations = []
        
        # Enhanced citation patterns for file paths
        citation_patterns = [
            # Standard file paths
            r'(?:path to document|from|source).*?:\s*([^\s\n]+\.(?:txt|pdf|docx?|md|csv|json))',
            # Parenthetical citations with file paths
            r'\(([^)]+\.(?:txt|pdf|docx?|md|csv|json))\)',
            # Direct file references
            r'\b([a-zA-Z0-9_/-]+\.(?:txt|pdf|docx?|md|csv|json))\b',
            # Citations with annotations
            r'\b([a-zA-Z0-9_/-]+_annotations\.txt)\b',
            # Path-like structures
            r'\b((?:[a-zA-Z0-9_-]+/)+[a-zA-Z0-9_-]+\.(?:txt|pdf|docx?|md|csv|json))\b'
        ]
        
        for pattern in citation_patterns:
            matches = re.findall(pattern, section_text, re.IGNORECASE)
            citations.extend(matches)
        
        # Clean and deduplicate citations
        cleaned_citations = []
        seen = set()
        for citation in citations:
            clean_citation = citation.strip().strip('.,):')
            if clean_citation not in seen and len(clean_citation) > 5:
                cleaned_citations.append(clean_citation)
                seen.add(clean_citation)
        
        return cleaned_citations
    
    def extract_general_citations(self, text: str) -> List[str]:
        """Extract all citations from text as fallback"""
        citations = []
        
        # Comprehensive citation patterns
        patterns = [
            r'(?:path to document|from|source).*?:\s*([^\s\n]+\.(?:txt|pdf|docx?|md|csv|json))',
            r'\(([^)]+\.(?:txt|pdf|docx?|md|csv|json))\)',
            r'\b([a-zA-Z0-9_/-]+\.(?:txt|pdf|docx?|md|csv|json))\b',
            r'\b([a-zA-Z0-9_/-]+_annotations\.txt)\b',
            r'(?:Reference|Ref|From):\s*([^\n]+\.(?:txt|pdf|docx?|md|csv|json))',
            r'\b((?:[a-zA-Z0-9_-]+/)+[a-zA-Z0-9_-]+\.(?:txt|pdf|docx?|md|csv|json))\b'
        ]
        
        for pattern in patterns:
            matches = re.findall(pattern, text, re.IGNORECASE)
            citations.extend(matches)
        
        # Clean and deduplicate
        cleaned_citations = []
        seen = set()
        for citation in citations:
            clean_citation = citation.strip().strip('.,):')
            if clean_citation not in seen and len(clean_citation) > 5:
                cleaned_citations.append(clean_citation)
                seen.add(clean_citation)
        
        return cleaned_citations
    
    def extract_search_keywords(self, query: str) -> List[str]:
        """Extract search keywords from follow-up query"""
        # Remove common question words and phrases
        stop_words = {
            'what', 'where', 'when', 'how', 'why', 'who', 'which', 'that', 'this',
            'are', 'is', 'was', 'were', 'the', 'a', 'an', 'and', 'or', 'but',
            'conditions', 'details', 'information', 'about', 'of', 'for', 'in'
        }
        
        # Split query into words and filter
        words = re.findall(r'\b\w+\b', query.lower())
        keywords = [word for word in words if word not in stop_words and len(word) > 2]
        
        # Add compound terms (hyphenated words)
        compound_terms = re.findall(r'\b\w+(?:-\w+)+\b', query, re.IGNORECASE)
        keywords.extend(compound_terms)
        
        # Add technical terms
        technical_patterns = [
            r'\b(?:photo)?ATRP\b',
            r'\b\w*catalyz\w*\b',
            r'\b\w*polymer\w*\b',
            r'\b\w*synthesis\b',
            r'\b\w*reaction\b'
        ]
        
        for pattern in technical_patterns:
            matches = re.findall(pattern, query, re.IGNORECASE)
            keywords.extend(matches)
        
        return list(set(keywords))  # Remove duplicates
    
    def _split_response_into_sections(self, text: str) -> List[str]:
        """Split response text into logical sections"""
        # Split by common section delimiters
        sections = []
        
        # Split by headers (lines starting with #, ##, etc.)
        header_sections = re.split(r'\n(?=#{1,4}\s)', text)
        if len(header_sections) > 1:
            sections.extend(header_sections)
        
        # Split by bullet points or numbered lists
        list_sections = re.split(r'\n(?=\s*[-*•]\s|\s*\d+\.)', text)
        if len(list_sections) > 1:
            sections.extend(list_sections)
        
        # Split by paragraph breaks (double newlines)
        paragraph_sections = re.split(r'\n\s*\n', text)
        sections.extend(paragraph_sections)
        
        # Remove duplicates and empty sections
        unique_sections = []
        seen = set()
        for section in sections:
            section = section.strip()
            if section and section not in seen and len(section) > 50:
                unique_sections.append(section)
                seen.add(section)
        
        return unique_sections if unique_sections else [text]
    
    def _score_section_relevance(self, section: str, keywords: List[str]) -> int:
        """Score a section's relevance to the follow-up query keywords"""
        section_lower = section.lower()
        score = 0
        
        for keyword in keywords:
            keyword_lower = keyword.lower()
            # Count occurrences of keyword in section
            score += section_lower.count(keyword_lower)
            
            # Bonus for technical terms
            if any(tech in keyword_lower for tech in ['atrp', 'polymer', 'catalyst', 'synthesis']):
                score += 2
            
            # Bonus for keywords in headers or emphasis
            if re.search(rf'\b{re.escape(keyword_lower)}\b', section_lower):
                score += 1
        
        return score
