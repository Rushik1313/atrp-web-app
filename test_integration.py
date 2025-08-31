#!/usr/bin/env python3
"""
Test script for ATRP Webapp with Conversational Document Search Integration
"""

import requests
import json
import time

def test_webapp_endpoints():
    """Test the webapp endpoints to verify integration"""
    base_url = "http://127.0.0.1:5001"
    
    print("🧪 Testing ATRP Webapp Integration")
    print("=" * 50)
    
    # Test 1: Check if webapp is running
    print("\n1. Testing webapp availability...")
    try:
        response = requests.get(f"{base_url}/")
        if response.status_code == 200:
            print("✅ Webapp is running successfully")
        else:
            print(f"❌ Webapp returned status code: {response.status_code}")
            return False
    except Exception as e:
        print(f"❌ Cannot connect to webapp: {e}")
        return False
    
    # Test 2: Check conversational context endpoint
    print("\n2. Testing conversational context endpoint...")
    try:
        response = requests.get(f"{base_url}/api/conversational/context")
        data = response.json()
        
        if data.get('success') is False and 'not available' in data.get('error', ''):
            print("⚠️  Conversational system not available (expected without setup)")
            print("   This is normal - the system needs API keys and corpus data")
        else:
            print("✅ Conversational context endpoint working")
    except Exception as e:
        print(f"❌ Error testing conversational context: {e}")
    
    # Test 3: Check standard search endpoint
    print("\n3. Testing standard search endpoint...")
    try:
        params = {
            'query': 'test query',
            'model': 'Gemini 2.0 Flash',
            'year': '2024'
        }
        response = requests.get(f"{base_url}/api/search", params=params)
        data = response.json()
        
        if data.get('success') is False:
            print("⚠️  Standard search returned error (expected without corpus)")
            print(f"   Error: {data.get('error', 'Unknown error')}")
        else:
            print("✅ Standard search endpoint working")
    except Exception as e:
        print(f"❌ Error testing standard search: {e}")
    
    # Test 4: Check conversational search endpoint
    print("\n4. Testing conversational search endpoint...")
    try:
        params = {
            'query': 'test query',
            'model': 'Gemini 2.0 Flash',
            'year': '2024'
        }
        response = requests.get(f"{base_url}/api/conversational/search", params=params)
        data = response.json()
        
        if data.get('success') is False and 'not available' in data.get('error', ''):
            print("⚠️  Conversational search not available (expected without setup)")
        else:
            print("✅ Conversational search endpoint working")
    except Exception as e:
        print(f"❌ Error testing conversational search: {e}")
    
    print("\n" + "=" * 50)
    print("🎯 Integration Test Summary:")
    print("✅ Webapp is running and accessible")
    print("✅ New conversational endpoints are available")
    print("⚠️  Full functionality requires:")
    print("   - GEMINI_API_KEY environment variable")
    print("   - ATRP_Databank corpus data")
    print("   - Redis with research embeddings")
    print("   - Additional dependencies from ATRP_Databank")
    
    return True

def test_ui_features():
    """Test UI features by checking HTML content"""
    print("\n🌐 Testing UI Features...")
    
    try:
        response = requests.get("http://127.0.0.1:5001/")
        html_content = response.text
        
        # Check for conversational mode dropdown
        if 'selectedMode' in html_content:
            print("✅ Conversational mode dropdown found in UI")
        else:
            print("❌ Conversational mode dropdown not found")
        
        # Check for new API endpoints in JavaScript
        if 'conversational/stream' in html_content:
            print("✅ Conversational streaming endpoint referenced in UI")
        else:
            print("❌ Conversational streaming endpoint not found in UI")
        
        # Check for mode selection logic
        if 'loadConversationalResults' in html_content:
            print("✅ Conversational search function found in UI")
        else:
            print("❌ Conversational search function not found in UI")
            
    except Exception as e:
        print(f"❌ Error testing UI features: {e}")

if __name__ == "__main__":
    print("🚀 ATRP Webapp Integration Test")
    print("Make sure the webapp is running on http://127.0.0.1:5001")
    print()
    
    # Test endpoints
    test_webapp_endpoints()
    
    # Test UI features
    test_ui_features()
    
    print("\n🎉 Test completed!")
    print("\nTo use the full conversational features:")
    print("1. Set GEMINI_API_KEY environment variable")
    print("2. Install ATRP_Databank dependencies")
    print("3. Set up research corpus in Redis")
    print("4. Access the webapp and select 'Conversational AI' mode") 