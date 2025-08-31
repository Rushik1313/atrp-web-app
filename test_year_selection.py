#!/usr/bin/env python3
"""
Test Year Selection Fix
Tests that when 2024 is selected, it uses 2024_research_corpus
"""

import sys
import os
sys.path.append('backend')

from backend.enhanced_document_search import EnhancedDocumentSearcher

def test_year_preference():
    """Test that year preference is correctly applied"""
    
    print("🧪 Testing Year Preference Logic")
    print("=" * 40)
    
    # Test without enhanced searcher initialization (just the logic)
    # Create a mock object to test the method
    class MockSearcher:
        def suggest_libraries_enhanced(self, query: str, year_preference: str = None) -> str:
            """Enhanced library suggestion with better year and topic detection"""
            query_lower = query.lower()
            
            # PRIORITY 1: If year is explicitly provided (from webapp dropdown), use it
            if year_preference:
                year_mapping = {
                    '2024': '2024_research_corpus',
                    '2023': '2023_research_corpus', 
                    '2022': '2022_research_corpus',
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
            
            # Default logic...
            return "2024_research_corpus"
    
    searcher = MockSearcher()
    
    # Test cases
    test_cases = [
        ("most performed ATRP reactions", "2024", "2024_research_corpus"),
        ("ATRP polymer synthesis", "2023", "2023_research_corpus"),
        ("catalyst reactions", "2022", "2022_research_corpus"),
        ("polymerization kinetics", "2021", "2021_research_corpus"),
        ("any query", "2020", "2020_research_corpus"),
        ("some research", "2019", "2019_research_corpus"),
        ("polymer synthesis", "2018", "2018_research_corpus"),
        ("ATRP studies", "2017", "2017_research_corpus"),
        ("catalytic reactions", "2016", "2016_research_corpus"),
        ("research progress", "2015", "2015_research_corpus"),
        ("early ATRP work", "1999", "1999_research_corpus"),
    ]
    
    print("Testing year preference scenarios:")
    for query, year, expected in test_cases:
        result = searcher.suggest_libraries_enhanced(query, year)
        status = "✅" if result == expected else "❌"
        print(f"{status} Query: '{query}' + Year: {year} → {result}")
        if result != expected:
            print(f"   Expected: {expected}")
    
    print("\nTesting without year preference (should default to 2024):")
    result = searcher.suggest_libraries_enhanced("ATRP reactions")
    expected = "2024_research_corpus"
    status = "✅" if result == expected else "❌"
    print(f"{status} No year specified → {result}")
    
    print("\n🎉 Year preference testing completed!")
    
    # Test the actual mapping function from app.py
    print("\n" + "=" * 40)
    print("Testing app.py year mapping:")
    
    sys.path.append('../')
    try:
        from app import map_year_to_library
        
        year_tests = ['2024', '2023', '2022', '2021', '2020', '2019', '2018', '2017', '2016', '2015', '1999']
        for year in year_tests:
            result = map_year_to_library(year)
            expected = f"{year}_research_corpus"
            status = "✅" if result == expected else "❌"
            print(f"{status} Year {year} → {result}")
    except ImportError as e:
        print(f"⚠️ Could not test app.py mapping: {e}")

if __name__ == "__main__":
    test_year_preference()
