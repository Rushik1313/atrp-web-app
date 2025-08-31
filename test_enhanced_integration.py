#!/usr/bin/env python3
"""
Test Enhanced Integration for ATRP Webapp
Tests the new enhanced search and follow-up functionality
"""

import sys
import os
import requests
import time

def test_webapp_endpoints():
    """Test the enhanced webapp endpoints"""
    base_url = "http://localhost:5001"
    
    print("🧪 Testing Enhanced ATRP Webapp Integration")
    print("=" * 50)
    
    # Test 1: Check if webapp is running
    print("1. Testing webapp availability...")
    try:
        response = requests.get(f"{base_url}/")
        if response.status_code == 200:
            print("✅ Webapp is running")
        else:
            print(f"❌ Webapp returned status {response.status_code}")
            return False
    except requests.exceptions.ConnectionError:
        print("❌ Cannot connect to webapp. Make sure it's running on port 5001")
        return False
    
    # Test 2: Test enhanced search endpoint
    print("\n2. Testing enhanced search endpoint...")
    try:
        params = {
            'query': 'ATRP polymer synthesis',
            'model': 'Gemini 2.0 Flash',
            'year': '2024'
        }
        response = requests.get(f"{base_url}/api/search/enhanced", params=params)
        
        if response.status_code == 200:
            data = response.json()
            if data.get('success'):
                print("✅ Enhanced search endpoint working")
                print(f"   Content length: {len(data.get('content', ''))}")
            else:
                print(f"❌ Enhanced search failed: {data.get('error')}")
        else:
            print(f"❌ Enhanced search endpoint returned status {response.status_code}")
    except Exception as e:
        print(f"❌ Error testing enhanced search: {e}")
    
    # Test 3: Test follow-up endpoint
    print("\n3. Testing follow-up endpoint...")
    try:
        params = {
            'query': 'What are the reaction conditions?'
        }
        response = requests.get(f"{base_url}/api/followup", params=params)
        
        if response.status_code == 200:
            data = response.json()
            if data.get('success'):
                print("✅ Follow-up endpoint working")
                print(f"   Content length: {len(data.get('content', ''))}")
            else:
                print(f"❌ Follow-up query failed: {data.get('error')}")
        else:
            print(f"❌ Follow-up endpoint returned status {response.status_code}")
    except Exception as e:
        print(f"❌ Error testing follow-up: {e}")
    
    # Test 4: Test search history endpoint
    print("\n4. Testing search history endpoint...")
    try:
        response = requests.get(f"{base_url}/api/search/history")
        
        if response.status_code == 200:
            data = response.json()
            if data.get('success'):
                print("✅ Search history endpoint working")
                print(f"   History entries: {len(data.get('history', []))}")
            else:
                print(f"❌ Search history failed: {data.get('error')}")
        else:
            print(f"❌ Search history endpoint returned status {response.status_code}")
    except Exception as e:
        print(f"❌ Error testing search history: {e}")
    
    print("\n🎉 Integration testing completed!")
    print("\nTo test the UI:")
    print(f"1. Open {base_url} in your browser")
    print("2. Try different search modes:")
    print("   - Standard: Original search functionality")
    print("   - Enhanced: Improved search with better corpus selection")
    print("   - Conversational: AI-powered conversational search")
    print("   - Follow-up: Citation-based follow-up queries")
    
    return True

if __name__ == "__main__":
    test_webapp_endpoints()
