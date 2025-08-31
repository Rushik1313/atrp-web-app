"""
AI Integration Module for ATRP Webapp
Handles Gemini AI integration for enhanced analysis and follow-up queries
"""

import os
from typing import Optional

# Initialize Gemini
GEMINI_AVAILABLE = False
gemini_model = None

try:
    import google.generativeai as genai
    GEMINI_AVAILABLE = True
    
    # Configure Gemini API
    api_key = os.getenv("GEMINI_API_KEY")
    if api_key:
        genai.configure(api_key=api_key)
        gemini_model = genai.GenerativeModel("models/gemini-2.5-flash")
        print("✅ Gemini AI integration initialized")
    else:
        GEMINI_AVAILABLE = False
        print("⚠️ GEMINI_API_KEY not found")
        
except ImportError:
    GEMINI_AVAILABLE = False
    print("⚠️ Google Generative AI not available")

class AIAnalyzer:
    """Handles AI-powered analysis using Gemini for enhanced search functionality"""
    
    def __init__(self):
        self.available = GEMINI_AVAILABLE
    
    def preprocess_followup_query(self, user_input: str, previous_context: str) -> dict:
        """
        Intelligently preprocess and enhance the follow-up query using AI
        Returns a dict with enhanced query, intent analysis, and search strategy
        """
        if not GEMINI_AVAILABLE:
            return {
                'enhanced_query': user_input,
                'intent': 'basic_search',
                'search_strategy': 'keyword_match',
                'keywords': user_input.split(),
                'context_needed': True
            }
        
        prompt = f"""You are an AI research assistant that helps understand and enhance follow-up queries. 

PREVIOUS CONTEXT (what the user searched for before):
{previous_context[:2000]}

USER'S FOLLOW-UP QUESTION: "{user_input}"

TASK: Analyze this follow-up question and provide a structured response to help search for the most relevant information.

ANALYSIS REQUIRED:
1. INTENT DETECTION: What is the user really asking for?
   - More details about something mentioned?
   - Specific experimental conditions?
   - Clarification of a concept?
   - Comparison between methods?
   - Results or outcomes?

2. ENHANCED QUERY: Rewrite the user's question to be more specific and searchable based on the context.
   - Include relevant technical terms from the context
   - Make implicit connections explicit
   - Add scientific context

3. SEARCH STRATEGY: What type of information should we prioritize?
   - Experimental procedures and conditions
   - Results and data
   - Technical specifications
   - Comparative information
   - Background theory

4. KEY ENTITIES: Extract specific entities mentioned:
   - Chemical compounds
   - Techniques/methods
   - Researchers/papers
   - Specific values/conditions

Provide your analysis in this EXACT JSON format (no extra text):
{{
    "intent": "detailed_conditions|clarification|comparison|results|theory",
    "enhanced_query": "enhanced version of the query with context",
    "search_strategy": "experimental_details|comparative_analysis|technical_specs|background_theory",
    "key_entities": ["entity1", "entity2", "entity3"],
    "keywords": ["keyword1", "keyword2", "keyword3"],
    "context_focus": "what specific aspect of the previous context is most relevant"
}}"""

        try:
            response = gemini_model.generate_content(prompt)
            if response and hasattr(response, 'text') and response.text:
                import json
                # Extract JSON from response
                text = response.text.strip()
                # Find JSON block
                start = text.find('{')
                end = text.rfind('}') + 1
                if start >= 0 and end > start:
                    json_text = text[start:end]
                    result = json.loads(json_text)
                    # Query enhancement successful
                    return result
        except Exception as e:
            print(f"Query preprocessing error: {e}")
        
        # Fallback to basic processing
        return {
            'enhanced_query': user_input,
            'intent': 'basic_search',
            'search_strategy': 'keyword_match',
            'keywords': user_input.split(),
            'context_needed': True
        }
    
    def analyze_technical_content(self, user_input: str, document_content: str) -> str:
        """Analyze technical document content to answer specific questions"""
        if not GEMINI_AVAILABLE:
            return self._fallback_analysis(user_input, document_content)
        
        prompt = f"""You are a research assistant helping extract specific technical information from documents that were previously cited as containing this information.

TASK: Answer this specific follow-up question about information that was mentioned in a previous search response.

FOLLOW-UP QUESTION: "{user_input}"

DOCUMENT CONTENT (from sources that previously mentioned this topic):
{document_content[:20000]}

CRITICAL INSTRUCTIONS:

1. SEARCH STRATEGY:
   - The user is asking about something that was specifically mentioned in these documents before
   - Look for the EXACT topic/system mentioned in the question
   - If the question mentions "Iron-Catalyzed PhotoATRP", search ONLY for iron/Fe-based systems
   - Ignore information about different systems (e.g., copper-based if asking about iron-based)

2. WHAT TO EXTRACT:
   - Experimental conditions: temperature, time, pressure, atmosphere
   - Reagent details: catalyst types, concentrations, ligands, solvents
   - Equipment: light sources, wavelengths, intensities, reaction vessels
   - Protocols: step-by-step procedures, reaction setup
   - Results: conversions, molecular weights, dispersities, yields

3. FORMAT YOUR ANSWER:
   - Start with: "Reaction conditions for [exact system from question]:"
   - List conditions as bullet points with specific values
   - Include source document name when citing specific data
   - If you find the information, be comprehensive and detailed

4. IF INFORMATION IS NOT FOUND:
   - State clearly: "The specific reaction conditions for [system] were not found in the browsed documents"
   - Mention what related information IS available (if any)
   - Suggest the detailed conditions might be in a different section of the same source

5. QUALITY CHECK:
   - Ensure your answer directly addresses the user's question
   - Don't provide information about different systems than what was asked
   - Include specific numerical values, units, and technical details

Answer the question now:"""

        try:
            # Use default Gemini configuration like the working standalone script
            response = gemini_model.generate_content(prompt)
            if response and hasattr(response, 'text') and response.text:
                return response.text.strip()
        except Exception as e:
            print(f"Gemini error: {e}")
            
            # Handle length-related errors specifically
            if "length limit" in str(e).lower() or "token" in str(e).lower():
                return "Found extensive technical information, but response was too long. Please ask for specific reaction conditions, catalysts, or a smaller subset of data."
        
        return self._fallback_analysis(user_input, document_content)
    
    def analyze_search_results(self, user_input: str, search_results: str) -> str:
        """Analyze search results to extract specific information"""
        if not GEMINI_AVAILABLE:
            return f"Found information about '{user_input}' in the search results, but detailed analysis requires Gemini AI."
        
        prompt = f"""You are a research assistant extracting specific technical information that was previously mentioned but needs more detailed conditions.

FOLLOW-UP QUESTION: "{user_input}"

AVAILABLE SEARCH RESULTS:
{search_results[:15000]}

TASK: The user is asking for detailed information about something that was mentioned in these search results. Extract the specific details they're asking for.

INSTRUCTIONS:

1. SEARCH FOCUS:
   - Look for the EXACT topic/system mentioned in the question
   - Extract any available details about reaction conditions, experimental setup, or technical parameters
   - Focus on the specific system asked about (don't mix up different catalytic systems)

2. EXTRACT ALL RELEVANT DETAILS:
   - Experimental conditions (temperature, time, atmosphere, pressure)
   - Catalyst information (type, concentration, ligands)
   - Solvents and reagents used
   - Equipment details (light sources, wavelengths, reaction vessels)
   - Quantitative results (conversions, yields, molecular weights)

3. ANSWER FORMAT:
   - If you find information: "Found details about [system from question]:" followed by bullet points
   - If partial information: State what you found and what's missing
   - If no specific details: "Limited information found about [system]. Available details include:" followed by any general mentions

4. BE SPECIFIC:
   - Include numerical values, units, and specific chemical names
   - Distinguish between different experimental systems clearly
   - Reference where in the text you found the information

Extract the requested information now:"""

        try:
            response = gemini_model.generate_content(prompt)
            if response and hasattr(response, 'text') and response.text:
                return response.text.strip()
        except Exception as e:
            print(f"Gemini error: {e}")
        
        return f"Could not analyze search results for '{user_input}' due to AI processing error."
    
    def generate_context_answer(self, user_input: str, last_query: str, context: str) -> str:
        """Generate context-aware responses based on previous search results"""
        if not GEMINI_AVAILABLE:
            return f"Based on our previous search about '{last_query}', here's the detailed information:\n\n{context[:1500]}"
        
        prompt = f"""You are a helpful scientific assistant. The user previously asked:
"{last_query}"

Here was the result:
{context[:3000]}

Now the user asks:
"{user_input}"

Based on the above context, generate a helpful and relevant answer. 
- If the context includes the answer, extract and summarize it.
- If the user is asking for clarification or elaboration, explain more based on the prior result.
- If the question is too vague or context doesn't cover it, ask for clarification.
"""
        
        try:
            response = gemini_model.generate_content(prompt)
            if response and hasattr(response, 'text') and response.text:
                return response.text.strip()
        except Exception as e:
            print(f"Gemini error: {e}")
        
        # Fallback to simple context-based response
        return f"Based on our previous search about '{last_query}', here's the detailed information:\n\n{context[:1500]}"
    
    def answer_followup_question(self, user_input: str, search_results: str) -> str:
        """Answer a follow-up question using search results"""
        if not GEMINI_AVAILABLE:
            return self._manual_keyword_search(user_input, search_results)
        
        prompt = f"""You are answering a follow-up question about research using search results.

FOLLOW-UP QUESTION: {user_input}

SEARCH RESULTS:
{search_results[:15000]}

INSTRUCTIONS:
1. Focus SPECIFICALLY on answering "{user_input}"
2. Look for ANY relevant information, even if not explicitly detailed
3. If specific technical details are found, provide them
4. If only general mentions exist, describe what is available
5. Be precise and focused - only answer what was asked
6. If the information isn't available, clearly state that and suggest what might help

Please provide a focused answer about the specific topic in the question."""

        try:
            response = gemini_model.generate_content(prompt)
            if response and hasattr(response, 'text') and response.text:
                return response.text.strip()
        except Exception as e:
            print(f"Gemini error: {e}")
        
        return self._manual_keyword_search(user_input, search_results)
    
    def _fallback_analysis(self, user_input: str, document_content: str) -> str:
        """Manual fallback analysis when Gemini is unavailable"""
        # Extract query-specific terms
        query_words = [word.lower().strip('?.,!') for word in user_input.split() if len(word) > 2]
        
        # Search for relevant technical sections
        content_lines = document_content.split('\n')
        relevant_sections = []
        
        # Expanded technical keywords for better matching
        technical_keywords = [
            'temperature', 'temp', '°C', 'celsius', 'reaction conditions',
            'solvent', 'catalyst', 'time', 'hours', 'minutes', 'conditions',
            'concentration', 'mol%', 'equiv', 'pressure', 'initiator',
            'procedure', 'method', 'protocol', 'synthesis', 'polymerization',
            'thiolate', 'anionic', 'dispersity', 'molecular weight', 'conversion',
            'dmt', 'dmf', 'thf', 'acetonitrile', 'deoxygenated', 'argon', 'nitrogen'
        ]
        
        for i, line in enumerate(content_lines):
            line_lower = line.lower()
            
            # Check if line contains query terms AND technical keywords
            query_match = any(word in line_lower for word in query_words)
            tech_match = any(keyword in line_lower for keyword in technical_keywords)
            
            if query_match or (tech_match and any(word in line_lower for word in query_words[:2])):
                # Include context around the relevant line
                start = max(0, i-5)
                end = min(len(content_lines), i+7)
                section = "\n".join(content_lines[start:end])
                relevant_sections.append(section)
        
        if relevant_sections:
            unique_sections = list(dict.fromkeys(relevant_sections))  # Remove duplicates
            return f"Found specific technical details about '{user_input}':\n\n" + "\n\n---\n\n".join(unique_sections[:5])
        else:
            return f"Searched through the documents but did not find specific technical details about '{user_input}'. The documents may contain general information but not the specific conditions you're asking about."
    
    def intelligent_context_search(self, query_analysis: dict, previous_context: str) -> str:
        """
        Use AI analysis to intelligently search through previous context
        """
        if not GEMINI_AVAILABLE:
            return self._manual_keyword_search(query_analysis['enhanced_query'], previous_context)
        
        enhanced_query = query_analysis['enhanced_query']
        intent = query_analysis.get('intent', 'basic_search')
        search_strategy = query_analysis.get('search_strategy', 'keyword_match')
        key_entities = query_analysis.get('key_entities', [])
        
        prompt = f"""You are a research assistant extracting specific information from a research document to answer a follow-up question.

ORIGINAL QUESTION: "{enhanced_query}"
QUESTION INTENT: {intent}
SEARCH STRATEGY: {search_strategy}
KEY ENTITIES TO LOOK FOR: {', '.join(key_entities)}

DOCUMENT CONTENT:
{previous_context[:20000]}

TASK: Based on the intent and strategy, extract the most relevant information to answer the user's question.

INSTRUCTIONS BY INTENT:
- detailed_conditions: Extract experimental conditions, parameters, procedures, protocols
- clarification: Explain concepts, methods, or terminology mentioned in the document
- comparison: Find and compare different methods, approaches, or results
- results: Extract data, outcomes, conversions, yields, molecular weights
- theory: Explain underlying principles, mechanisms, or theoretical background

RESPONSE FORMAT:
1. If specific information is found: Provide detailed answer with exact values, conditions, and procedures
2. If partial information exists: State what was found and what details might be missing
3. If no specific information: Clearly state that the requested details weren't found, but mention any related information available

QUALITY REQUIREMENTS:
- Include specific numerical values, units, chemical names
- Cite specific sections or data when available
- Be precise about what system/method the information refers to
- Don't mix information from different experimental systems

Answer the follow-up question now:"""

        try:
            # Use default Gemini configuration like the working standalone script
            response = gemini_model.generate_content(prompt)
            if response and hasattr(response, 'text') and response.text:
                result = response.text.strip()
                print(f"🎯 AI Context Search: Found relevant information using {search_strategy} strategy")
                return result
        except Exception as e:
            print(f"Intelligent context search error: {e}")
            
            # Handle length-related errors specifically
            if "length limit" in str(e).lower() or "token" in str(e).lower():
                return f"The search found extensive results for '{enhanced_query}', but the response was too long to display completely. Please try asking for a more specific aspect (e.g., 'top 5 ATRP reactions' or 'ATRP reactions with highest conversion')."
        
        return self._manual_keyword_search(enhanced_query, previous_context)
    
    def _manual_keyword_search(self, user_input: str, search_results: str) -> str:
        """Manual keyword search fallback"""
        query_words = [word.lower().strip('?.,!') for word in user_input.split() if len(word) > 2]
        content_lines = search_results.split('\n')
        relevant_lines = []
        
        for line in content_lines:
            line_lower = line.lower()
            if any(word in line_lower for word in query_words):
                relevant_lines.append(line.strip())
        
        if relevant_lines:
            return f"Found mentions of your topic in the previous results:\n\n" + "\n".join(relevant_lines[:10])
        else:
            return f"Could not find specific technical details about '{user_input}' in the available context. You may want to try a new search for more comprehensive information."
