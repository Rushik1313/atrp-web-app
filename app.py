from flask import Flask, render_template, jsonify, request, Response, send_from_directory
import os
import subprocess
import threading
import tempfile
import time
import json

# Add imports for the conversational system
import sys
import os
from pathlib import Path

# Add ATRP_Databank to path
atrp_databank_path = os.path.join(os.path.dirname(__file__), '..', 'ATRP_Databank')
sys.path.append(atrp_databank_path)

# Import the conversational system
try:
    from conversational_doc_search_gemini import ATRPDocSearchSystem
    CONVERSATIONAL_AVAILABLE = True
except ImportError as e:
    print(f"Warning: Conversational system not available: {e}")
    CONVERSATIONAL_AVAILABLE = False

# Import enhanced backend modules
try:
    from backend.enhanced_document_search import EnhancedDocumentSearcher
    from backend.followup_handler import FollowupHandler
    from backend.ai_integration import AIAnalyzer
    ENHANCED_MODULES_AVAILABLE = True
    print("✅ Enhanced backend modules imported successfully")
except ImportError as e:
    print(f"Warning: Enhanced modules not available: {e}")
    ENHANCED_MODULES_AVAILABLE = False

# Global system instances
conversational_system = None
enhanced_searcher = None
followup_handler = None
ai_analyzer = None
search_history = []  # Store search history for follow-up queries

def initialize_conversational_system():
    """Initialize the conversational document search system"""
    global conversational_system
    if CONVERSATIONAL_AVAILABLE and conversational_system is None:
        try:
            conversational_system = ATRPDocSearchSystem()
            print("✅ Conversational document search system initialized")
        except Exception as e:
            print(f"❌ Failed to initialize conversational system: {e}")
            conversational_system = None

def initialize_enhanced_systems():
    """Initialize enhanced backend systems"""
    global enhanced_searcher, followup_handler, ai_analyzer
    if ENHANCED_MODULES_AVAILABLE:
        try:
            if enhanced_searcher is None:
                enhanced_searcher = EnhancedDocumentSearcher()
                print("✅ Enhanced document searcher initialized")
            
            if ai_analyzer is None:
                ai_analyzer = AIAnalyzer()
                print("✅ AI analyzer initialized")
            
            if followup_handler is None and enhanced_searcher is not None:
                followup_handler = FollowupHandler(enhanced_searcher)
                print("✅ Follow-up handler initialized")
                
        except Exception as e:
            print(f"❌ Failed to initialize enhanced systems: {e}")
            return False
    return True

app = Flask(__name__)

def map_model_name(frontend_model):
    """Map frontend model display names to backend model arguments"""
    model_mapping = {
        'Gemini 2.0 Flash': 'gemini-2.0-flash',
        'Gemini 2.5 Pro': 'gemini-2.5-pro',
        'Gemini 2.5 Flash': 'gemini-2.5-flash',
        'Gemini 2.5 Flash-lite': 'gemini-2.5-flash-lite'
    }
    return model_mapping.get(frontend_model, 'gemini-2.5-flash')

def map_year_to_library(frontend_year):
    """Map frontend year selections to backend library arguments"""
    year_mapping = {
        '2024': '2024_research_corpus',
        '2023': '2023_research_corpus', 
        '2022': '2022_research_corpus',  # Use standard naming consistently
        '2021': '2021_research_corpus',
        '2020': '2020_research_corpus',
        '2019': '2019_research_corpus',
        '2018': '2018_research_corpus',
        '2017': '2017_research_corpus',
        '2016': '2016_research_corpus',
        '2015': '2015_research_corpus',
        '1999': '1999_research_corpus'
    }
    return year_mapping.get(frontend_year, '2024_research_corpus')

def load_example_response():
    """Load and format the example response from example.txt"""
    try:
        # Get the path to example.txt relative to the app
        example_path = os.path.join(os.path.dirname(__file__), 'example.txt')
        
        with open(example_path, 'r', encoding='utf-8') as file:
            content = file.read()
        
        # Parse and format the content with proper structure
        html_content = parse_scientific_report(content)
        
        return html_content
    except FileNotFoundError:
        return "<p>Example response file not found.</p>"
    except Exception as e:
        return f"<p>Error loading example response: {str(e)}</p>"

def parse_scientific_report(content):
    """Parse the scientific report text and convert to structured HTML"""
    import re
    
    lines = content.strip().split('\n')
    html_lines = []
    
    for line in lines:
        line = line.strip()
        if not line:
            continue
            
        # Main section headers (bold text followed by colon, standalone)
        if re.match(r'^\*\*[^*]+:\*\*$', line):
            header_text = re.sub(r'^\*\*([^*]+):\*\*$', r'\1', line)
            html_lines.append(f'<h2>{header_text}</h2>')
            
        # Numbered project headers (e.g., "1. **Project Name:**")
        elif re.match(r'^\d+\.\s+\*\*[^*]+:\*\*', line):
            header_text = re.sub(r'^\d+\.\s+\*\*([^*]+):\*\*.*$', r'\1', line)
            html_lines.append(f'<h3>{header_text}</h3>')
            
        # Regular bullet points (starting with *)
        elif re.match(r'^\s*\*\s+', line):
            # Remove asterisk and format the content
            formatted_line = re.sub(r'^\s*\*\s+', '', line)
            formatted_line = format_inline_elements(formatted_line)
            
            # Determine indentation level for nested lists
            indent_level = len(re.match(r'^(\s*)', line).group(1)) // 4
            if indent_level > 0:
                html_lines.append(f'<li class="indent-{indent_level}">{formatted_line}</li>')
            else:
                html_lines.append(f'<li>{formatted_line}</li>')
                
        # Regular paragraphs
        else:
            formatted_line = format_inline_elements(line)
            html_lines.append(f'<p>{formatted_line}</p>')
    
    # Wrap list items in proper ul tags
    html_content = '\n'.join(html_lines)
    html_content = wrap_list_items(html_content)
    
    return html_content

def format_inline_elements(text):
    """Format bold text and other inline elements"""
    import re
    import os
    
    # SIMPLE SOURCE PARSING - START FRESH
    def process_sources(text):
        """Find any parentheses containing filenames and convert to source links"""
        
        # Look for any parentheses that contain what looks like filenames
        def replace_with_source(match):
            content = match.group(1).strip()
            
            # Split by commas to handle multiple files
            files = [f.strip() for f in content.split(',')]
            clean_files = []
            
            for file in files:
                # Remove common prefixes
                file = re.sub(r'^(Source:\s*|source:\s*|from\s*|ref:\s*)', '', file, flags=re.IGNORECASE)
                file = file.strip()
                
                # Remove quotes
                file = re.sub(r'^["\']|["\']$', '', file)
                file = file.strip()
                
                # Unescape underscores
                file = file.replace('\\_', '_')
                
                # Check if this looks like a filename
                if (file and 
                    (file.endswith('.txt') or file.endswith('.pdf') or file.endswith('.doc') or 
                     file.endswith('.docx') or file.endswith('.md') or file.endswith('.csv') or 
                     file.endswith('.json') or '_annotations' in file)):
                    
                    # Extract just the filename if it's a path
                    filename = os.path.basename(file)
                    if filename:
                        clean_files.append(filename)
                    else:
                        clean_files.append(file)
            
            # If we found any files, replace with source link
            if clean_files:
                sources_display = ', '.join(clean_files)
                return f'<span class="source-tooltip" data-tooltip="{sources_display}">(source)</span>'
            else:
                return match.group(0)  # Return original
        
        # Also handle standalone file paths
        def replace_standalone_path(match):
            path = match.group(0)
            filename = os.path.basename(path)
            if filename:
                return f'<span class="source-tooltip" data-tooltip="{filename}">(source)</span>'
            return path
        
        # Replace standalone file paths first
        text = re.sub(r'/(?:Users|home)/[^,\s]+\.(?:txt|pdf|docx|doc|md|csv|json)', replace_standalone_path, text)
        
        # Then replace parentheses with potential filenames
        text = re.sub(r'\(([^)]+)\)', replace_with_source, text)
        
        return text
    
    # Process sources
    text = process_sources(text)
    
    # Convert **text** to <strong>text</strong>
    text = re.sub(r'\*\*([^*]+)\*\*', r'<strong>\1</strong>', text)
    # Convert *text* to <em>text</em> (but be careful not to affect bullet points)
    text = re.sub(r'(?<!\*)\*([^*]+)\*(?!\*)', r'<em>\1</em>', text)
    return text

def wrap_list_items(html_content):
    """Wrap consecutive <li> elements in <ul> tags"""
    import re
    
    # Split by lines and process
    lines = html_content.split('\n')
    result_lines = []
    in_list = False
    
    for line in lines:
        if line.strip().startswith('<li'):
            if not in_list:
                result_lines.append('<ul>')
                in_list = True
            result_lines.append(line)
        else:
            if in_list:
                result_lines.append('</ul>')
                in_list = False
            result_lines.append(line)
    
    # Close any open list
    if in_list:
        result_lines.append('</ul>')
    
    return '\n'.join(result_lines)

@app.route('/')
def index():
    """Game of Life background animation"""
    # Initialize all systems on first page load
    initialize_conversational_system()
    initialize_enhanced_systems()
    return render_template('index.html')

@app.route('/test')
def test_page():
    """Test page for debugging"""
    return send_from_directory('.', 'test_page.html')

@app.route('/test_dropdown_fix.html')
def test_dropdown_fix():
    """Test dropdown fix page"""
    return send_from_directory('.', 'test_dropdown_fix.html')

@app.route('/dashboard')
def dashboard():
    """Dashboard with analytics and recent searches"""
    return render_template('dashboard.html')

@app.route('/library')
def library():
    """Document library page"""
    return render_template('library.html')

@app.route('/analytics')
def analytics():
    """Analytics page"""
    return render_template('analytics.html')

@app.route('/api/stats')
def api_stats():
    """API endpoint for dashboard statistics"""
    # In a real implementation, you'd fetch this from a database
    stats = {
        'totalSearches': 1247,
        'documentsIndexed': 45892,
        'aiQueries': 658,
        'successRate': 0.92,
        'avgResponseTime': 2.3
    }
    
    return jsonify({
        'success': True,
        'data': stats
    })

@app.route('/api/recent-searches')
def api_recent_searches():
    """API endpoint for recent searches"""
    # In a real implementation, you'd fetch this from a database
    searches = [
        {
            'id': 1,
            'query': 'photo-ATRP methylene blue',
            'type': 'conversational',
            'results_count': 24,
            'timestamp': '2024-01-15T10:30:00Z'
        },
        {
            'id': 2,
            'query': 'polymerization kinetics',
            'type': 'standard',
            'results_count': 156,
            'timestamp': '2024-01-15T10:15:00Z'
        },
        {
            'id': 3,
            'query': 'copper catalysis ATRP',
            'type': 'conversational',
            'results_count': 89,
            'timestamp': '2024-01-15T09:45:00Z'
        }
    ]
    
    return jsonify({
        'success': True,
        'data': searches
    })

@app.route('/api/search')
def search():
    """API endpoint to execute Python documentation searcher and return results"""
    try:
        # Get parameters from request
        query = request.args.get('query', '').strip()
        model_raw = request.args.get('model', 'Gemini 2.0')
        year_raw = request.args.get('year', '2024')
        
        if not query:
            return jsonify({
                'success': False,
                'error': 'Query parameter is required'
            })
        
        # Map frontend values to backend arguments
        model = map_model_name(model_raw)
        library = map_year_to_library(year_raw)
        
        # Execute the Python command
        result = execute_documentation_search(query, model, library)
        
        if result['success']:
            # Store in search history for follow-up queries
            search_record = {
                'query': query,
                'original_query': query,
                'result': result['output'],
                'libraries': library,
                'timestamp': time.time(),
                'model': model_raw,
                'year': year_raw,
                'search_type': 'standard'
            }
            search_history.append(search_record)
            print(f"✅ Stored standard search in history: '{query}' (total: {len(search_history)})")
            
            # Keep only last 10 searches
            if len(search_history) > 10:
                search_history.pop(0)
            
            # Parse and format the output
            formatted_content = parse_search_output(result['output'])
            return jsonify({
                'success': True,
                'content': formatted_content
            })
        else:
            return jsonify({
                'success': False,
                'error': result['error']
            })
            
    except Exception as e:
        return jsonify({
            'success': False,
            'error': f'Server error: {str(e)}'
        })


@app.route('/api/search/stream')
def search_stream():
    """API endpoint to stream search progress in real-time"""
    try:
        # Get parameters from request
        query = request.args.get('query', '').strip()
        model_raw = request.args.get('model', 'Gemini 2.0')
        year_raw = request.args.get('year', '2024')
        
        if not query:
            def error_generator():
                yield f"data: {json.dumps({'error': 'Query parameter is required'})}\n\n"
            return Response(error_generator(), mimetype='text/plain')
        
        # Map frontend values to backend arguments
        model = map_model_name(model_raw)
        library = map_year_to_library(year_raw)
        
        # Stream the search progress
        return Response(
            stream_documentation_search(query, model, library, model_raw, year_raw),
            mimetype='text/event-stream',
            headers={
                'Cache-Control': 'no-cache',
                'Connection': 'keep-alive',
                'Access-Control-Allow-Origin': '*'
            }
        )
            
    except Exception as e:
        def error_generator():
            yield f"data: {json.dumps({'error': f'Server error: {str(e)}'})}\n\n"
        return Response(error_generator(), mimetype='text/plain')


@app.route('/api/conversational/search')
def conversational_search():
    """API endpoint for conversational document search"""
    try:
        # Initialize conversational system if not already done
        initialize_conversational_system()
        
        if not CONVERSATIONAL_AVAILABLE or conversational_system is None:
            return jsonify({
                'success': False,
                'error': 'Conversational system not available'
            })
        
        # Get parameters from request
        query = request.args.get('query', '').strip()
        year_raw = request.args.get('year', '2024')
        
        if not query:
            return jsonify({
                'success': False,
                'error': 'Query parameter is required'
            })
        
        # Map year to library format
        library = map_year_to_library(year_raw)
        
        # Use the conversational system to search
        result = conversational_system.search_documents(query, library)
        
        # Add to conversation history
        conversational_system.add_to_conversation("user", query)
        conversational_system.add_to_conversation("assistant", result)
        
        return jsonify({
            'success': True,
            'content': result,
            'strategy': conversational_system.decide_query_strategy_enhanced(query)
        })
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': f'Conversational search error: {str(e)}'
        })


@app.route('/api/conversational/stream')
def conversational_search_stream():
    """API endpoint to stream conversational search progress in real-time"""
    try:
        # Initialize conversational system if not already done
        initialize_conversational_system()
        
        if not CONVERSATIONAL_AVAILABLE or conversational_system is None:
            def error_generator():
                yield f"data: {json.dumps({'error': 'Conversational system not available'})}\n\n"
            return Response(error_generator(), mimetype='text/plain')
        
        # Get parameters from request
        query = request.args.get('query', '').strip()
        year_raw = request.args.get('year', '2024')
        
        if not query:
            def error_generator():
                yield f"data: {json.dumps({'error': 'Query parameter is required'})}\n\n"
            return Response(error_generator(), mimetype='text/plain')
        
        # Map year to library format
        library = map_year_to_library(year_raw)
        
        def stream_conversational_search():
            try:
                # Send initial status
                yield f"data: {json.dumps({'status': 'Starting conversational search...'})}\n\n"
                
                # Determine strategy
                strategy = conversational_system.decide_query_strategy_enhanced(query)
                yield f"data: {json.dumps({'strategy': strategy})}\n\n"
                
                # Perform search
                yield f"data: {json.dumps({'status': f'Searching documents using {strategy} strategy...'})}\n\n"
                result = conversational_system.search_documents(query, library)
                
                # Add to conversation history
                conversational_system.add_to_conversation("user", query)
                conversational_system.add_to_conversation("assistant", result)
                
                # Send result
                yield f"data: {json.dumps({'content': result, 'status': 'Search completed'})}\n\n"
                
            except Exception as e:
                yield f"data: {json.dumps({'error': f'Search error: {str(e)}'})}\n\n"
        
        return Response(
            stream_conversational_search(),
            mimetype='text/event-stream',
            headers={
                'Cache-Control': 'no-cache',
                'Connection': 'keep-alive',
                'Access-Control-Allow-Origin': '*'
            }
        )
            
    except Exception as e:
        def error_generator():
            yield f"data: {json.dumps({'error': f'Server error: {str(e)}'})}\n\n"
        return Response(error_generator(), mimetype='text/plain')


@app.route('/api/conversational/context')
def get_conversation_context():
    """API endpoint to get current conversation context"""
    try:
        initialize_conversational_system()
        
        if not CONVERSATIONAL_AVAILABLE or conversational_system is None:
            return jsonify({
                'success': False,
                'error': 'Conversational system not available'
            })
        
        return jsonify({
            'success': True,
            'conversation_history': conversational_system.conversation_history,
            'search_results_history': conversational_system.search_results_history,
            'active_topics': conversational_system.conversation_context.get('active_topics', []),
            'key_entities': list(conversational_system.conversation_context.get('key_entities', set()))
        })
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': f'Error getting context: {str(e)}'
        })


@app.route('/api/conversational/clear')
def clear_conversation():
    """API endpoint to clear conversation history"""
    try:
        initialize_conversational_system()
        
        if not CONVERSATIONAL_AVAILABLE or conversational_system is None:
            return jsonify({
                'success': False,
                'error': 'Conversational system not available'
            })
        
        # Clear conversation history
        conversational_system.conversation_history = []
        conversational_system.search_results_history = []
        conversational_system.conversation_context = {
            'active_topics': [],
            'user_intent_history': [],
            'key_entities': set(),
            'conversation_state': 'new',
            'priority_memories': [],
        }
        
        return jsonify({
            'success': True,
            'message': 'Conversation history cleared'
        })
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': f'Error clearing conversation: {str(e)}'
        })


@app.route('/api/search/enhanced')
def enhanced_search():
    """Enhanced API endpoint for document search with improved functionality"""
    try:
        # Initialize enhanced systems if not already done
        if not initialize_enhanced_systems():
            return jsonify({
                'success': False,
                'error': 'Enhanced search system not available'
            })
        
        # Get parameters from request
        query = request.args.get('query', '').strip()
        model_raw = request.args.get('model', 'Gemini 2.0')
        year_raw = request.args.get('year', '2024')
        
        if not query:
            return jsonify({
                'success': False,
                'error': 'Query parameter is required'
            })
        
        # Extract enhanced search query
        search_query = enhanced_searcher.extract_search_query_enhanced(query)
        
        # Get enhanced library suggestions with year preference
        libraries = enhanced_searcher.suggest_libraries_enhanced(search_query, year_raw)
        
        # Perform enhanced document search
        result = enhanced_searcher.search_documents_enhanced(search_query, libraries)
        
        if result and "No results found" not in result:
            # Store in search history for follow-up queries
            search_record = {
                'query': search_query,
                'original_query': query,
                'result': result,
                'libraries': libraries,
                'timestamp': time.time(),
                'model': model_raw,
                'year': year_raw
            }
            search_history.append(search_record)
            print(f"✅ Stored enhanced search in history: '{search_query}' (total: {len(search_history)})")
            
            # Keep only last 10 searches
            if len(search_history) > 10:
                search_history.pop(0)
            
            # Parse and format the output
            formatted_content = parse_search_output(result)
            return jsonify({
                'success': True,
                'content': formatted_content,
                'enhanced': True
            })
        else:
            return jsonify({
                'success': False,
                'error': result if result else 'No results found'
            })
            
    except Exception as e:
        return jsonify({
            'success': False,
            'error': f'Enhanced search error: {str(e)}'
        })


@app.route('/api/search/advanced')
def advanced_search():
    """Advanced API endpoint combining Enhanced + Conversational functionality"""
    try:
        # Initialize both enhanced and conversational systems
        if not initialize_enhanced_systems():
            return jsonify({
                'success': False,
                'error': 'Advanced search system not available'
            })
        
        initialize_conversational_system()
        
        # Get parameters from request
        query = request.args.get('query', '').strip()
        model_raw = request.args.get('model', 'Gemini 2.0')
        year_raw = request.args.get('year', '2024')
        
        if not query:
            return jsonify({
                'success': False,
                'error': 'Query parameter is required'
            })
        
        # Use conversational system if available, fallback to enhanced
        if CONVERSATIONAL_AVAILABLE and conversational_system is not None:
            # Map year to library format
            library = map_year_to_library(year_raw)
            
            # Get query strategy from conversational system
            strategy = conversational_system.decide_query_strategy_enhanced(query)
            
            # Use conversational system to search with advanced features
            try:
                result = conversational_system.search_documents(query, library)
            except Exception as e:
                print(f"Conversational search error: {e}")
                
                # Handle length-related errors
                if "length limit" in str(e).lower() or "token" in str(e).lower():
                    result = f"""Found extensive data for '{query}', but the response was too large to display completely. 

**Try these more specific queries instead:**
- "top 10 most performed ATRP reactions"
- "ATRP reactions with highest conversion rates"
- "most common ATRP catalysts and conditions"
- "ATRP reactions by specific monomer type"

**Or ask for specific aspects:**
- "show me ATRP reaction conditions for methyl acrylate"
- "what are the typical temperatures for ATRP reactions?"
- "which catalysts are most commonly used in ATRP?"

This will help get more focused, actionable results!"""
                else:
                    # Fallback to enhanced search for other errors
                    print("Falling back to enhanced search due to conversational error")
                    search_query = enhanced_searcher.extract_search_query_enhanced(query)
                    libraries = enhanced_searcher.suggest_libraries_enhanced(search_query, year_raw)
                    result = enhanced_searcher.search_documents_enhanced(search_query, libraries)
                    if not result or "No results found" in result:
                        result = f"Search error occurred. Please try a more specific query about ATRP reactions."
            
            # Add to conversation history
            conversational_system.add_to_conversation("user", query)
            conversational_system.add_to_conversation("assistant", result)
            
            # Store in search history for follow-up queries
            search_record = {
                'query': query,
                'original_query': query,
                'result': result,
                'libraries': library,
                'timestamp': time.time(),
                'model': model_raw,
                'year': year_raw,
                'search_type': 'advanced_conversational',
                'strategy': strategy
            }
            search_history.append(search_record)
            print(f"✅ Stored advanced search in history: '{query}' (total: {len(search_history)})")
            
            # Keep only last 10 searches
            if len(search_history) > 10:
                search_history.pop(0)
            
            # Parse and format the output
            formatted_content = parse_search_output(result)
            
            return jsonify({
                'success': True,
                'content': formatted_content,
                'strategy': strategy,
                'advanced': True
            })
        else:
            # Fallback to enhanced search
            search_query = enhanced_searcher.extract_search_query_enhanced(query)
            libraries = enhanced_searcher.suggest_libraries_enhanced(search_query, year_raw)
            result = enhanced_searcher.search_documents_enhanced(search_query, libraries)
            
            if result and "No results found" not in result:
                # Store in search history
                search_record = {
                    'query': search_query,
                    'original_query': query,
                    'result': result,
                    'libraries': libraries,
                    'timestamp': time.time(),
                    'model': model_raw,
                    'year': year_raw,
                    'search_type': 'advanced_enhanced'
                }
                search_history.append(search_record)
                print(f"✅ Stored advanced search in history: '{search_query}' (total: {len(search_history)})")
                
                # Keep only last 10 searches
                if len(search_history) > 10:
                    search_history.pop(0)
                
                # Parse and format the output
                formatted_content = parse_search_output(result)
                return jsonify({
                    'success': True,
                    'content': formatted_content,
                    'advanced': True
                })
            else:
                return jsonify({
                    'success': False,
                    'error': result if result else 'No results found'
                })
            
    except Exception as e:
        return jsonify({
            'success': False,
            'error': f'Advanced search error: {str(e)}'
        })


@app.route('/api/followup')
def followup_query():
    """API endpoint for intelligent follow-up queries"""
    try:
        # Initialize enhanced systems if not already done
        if not initialize_enhanced_systems():
            return jsonify({
                'success': False,
                'error': 'Follow-up system not available'
            })
        
        # Get parameters from request
        query = request.args.get('query', '').strip()
        
        if not query:
            return jsonify({
                'success': False,
                'error': 'Query parameter is required'
            })
        
        # Debug: Log search history state
        # Processing follow-up query
        if search_history:
            for i, record in enumerate(search_history[-3:], 1):  # Show last 3 searches
                print(f"  {i}. Query: '{record.get('query', 'N/A')}' | Type: {record.get('search_type', 'N/A')}")
        else:
            print("  ⚠️ Search history is empty!")
        
        # Use follow-up handler to process the query
        result = followup_handler.handle_followup_query(query, search_history)
        
        if result:
            # Process the follow-up result through the same markdown parser as regular responses
            formatted_result = parse_markdown_content(result)
            return jsonify({
                'success': True,
                'content': formatted_result,
                'followup': True
            })
        else:
            return jsonify({
                'success': False,
                'error': 'Could not process follow-up query'
            })
            
    except Exception as e:
        return jsonify({
            'success': False,
            'error': f'Follow-up query error: {str(e)}'
        })


@app.route('/api/search/history')
def get_search_history():
    """Get search history for context"""
    try:
        # Return recent search history (last 5 searches)
        recent_history = search_history[-5:] if search_history else []
        
        # Format for frontend display
        formatted_history = []
        for search in recent_history:
            formatted_history.append({
                'query': search.get('original_query', search.get('query', '')),
                'timestamp': search.get('timestamp', 0),
                'libraries': search.get('libraries', ''),
                'has_result': bool(search.get('result', ''))
            })
        
        return jsonify({
            'success': True,
            'history': formatted_history
        })
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': f'Error getting search history: {str(e)}'
        })


def stream_documentation_search(query, model, library, model_raw=None, year_raw=None):
    """Stream the documentation search progress in real-time"""
    # Get the current working directory
    current_dir = os.getcwd()
    # ATRP_Databank is in the parent directory
    atrp_databank_dir = os.path.join(os.path.dirname(current_dir), 'ATRP_Databank')
    
    # Create a unique log file for this search
    import datetime
    timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    logs_dir = os.path.join(current_dir, "logs")
    log_file = os.path.join(logs_dir, f"search_progress_{timestamp}.log")
    
    # Ensure logs directory exists
    os.makedirs(logs_dir, exist_ok=True)
    
    # Write initial log header with query information
    try:
        with open(log_file, 'w', encoding='utf-8') as f:
            f.write("=" * 80 + "\n")
            f.write("ATRP DOCUMENTATION SEARCH LOG\n")
            f.write("=" * 80 + "\n")
            f.write(f"Timestamp: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write(f"Query: {query}\n")
            f.write(f"Model: {model}\n")
            f.write(f"Library: {library}\n")
            f.write("=" * 80 + "\n\n")
    except Exception as e:
        yield f"data: {json.dumps({'error': f'Could not initialize log file: {e}'})}\n\n"
        return
    
    try:
        # Check if ATRP_Databank directory exists
        if not os.path.exists(atrp_databank_dir):
            yield f"data: {json.dumps({'error': 'ATRP_Databank directory not found'})}\n\n"
            return
        
        # Create the command with output redirection to log file (append mode)
        command = f"""
        source /opt/anaconda3/etc/profile.d/conda.sh && \
        cd "{atrp_databank_dir}" && \
        conda activate atrp && \
        python documentation_searcher_with_apikey.py \
            --library "{library}" \
            --query "{query}" \
            --model "{model}" \
            --api-key "$GEMINI_API_KEY" 2>&1 | tee -a "{log_file}"
        """
        
        # Send initial progress update
        yield f"data: {json.dumps({'type': 'progress', 'message': 'Starting documentation search...', 'stage': 'initializing'})}\n\n"
        
        # Starting search process
        
        # Flush the initial yield
        import sys
        sys.stdout.flush()
        
        # Start the subprocess without capturing stdout (let tee handle it)
        process = subprocess.Popen(
            command,
            shell=True,
            text=True
        )
        
        # Monitor the log file and process output
        last_position = 0
        max_wait_time = 300  # 5 minutes timeout
        start_time = time.time()
        
        while process.poll() is None:
            # Check for timeout
            if time.time() - start_time > max_wait_time:
                process.terminate()
                yield f"data: {json.dumps({'error': 'Search timed out after 5 minutes'})}\n\n"
                return
            
            # Read new content from log file
            if os.path.exists(log_file):
                try:
                    with open(log_file, 'r', encoding='utf-8') as f:
                        f.seek(last_position)
                        new_content = f.read()
                        last_position = f.tell()
                        
                        if new_content:
                            # Parse the content for progress indicators
                            lines = new_content.strip().split('\n')
                            for line in lines:
                                progress_update = parse_progress_content(line)
                                if progress_update:
                                    # Sending progress update
                                    yield f"data: {json.dumps(progress_update)}\n\n"
                        else:
                            # Send heartbeat to keep connection alive
                            yield f": heartbeat\n\n"
                except Exception as e:
                    # Error reading log file
                    # Send a generic progress update if file reading fails
                    yield f"data: {json.dumps({'type': 'progress', 'message': 'Processing...', 'stage': 'processing'})}\n\n"
            else:
                # Log file doesn't exist yet, send heartbeat
                yield f": waiting for log file\n\n"
            
            time.sleep(1.0)  # Check every second
        
        # Process finished, get final result
        return_code = process.returncode
        
        if return_code == 0:
            # Read final output and format it
            try:
                with open(log_file, 'r', encoding='utf-8') as f:
                    full_output = f.read()
                
                formatted_content = parse_search_output(full_output)
                
                # Store in search history for follow-up queries
                search_record = {
                    'query': query,
                    'original_query': query,
                    'result': full_output,
                    'libraries': library,
                    'timestamp': time.time(),
                    'model': model_raw or model,
                    'year': year_raw or '2024',
                    'search_type': 'standard_stream'
                }
                search_history.append(search_record)
                print(f"✅ Stored streaming search in history: '{query}' (total: {len(search_history)})")
                
                # Keep only last 10 searches
                if len(search_history) > 10:
                    search_history.pop(0)
                
                # Save the log file with a descriptive name in the logs folder
                saved_log_name = f"search_result_{timestamp}.log"
                saved_log_path = os.path.join(logs_dir, saved_log_name)
                os.rename(log_file, saved_log_path)
                
                yield f"data: {json.dumps({'type': 'complete', 'content': formatted_content})}\n\n"
            except Exception as e:
                yield f"data: {json.dumps({'error': f'Failed to read final results: {str(e)}'})}\n\n"
        else:
            # Error occurred
            try:
                if os.path.exists(log_file):
                    error_log_name = f"search_error_{timestamp}.log"
                    error_log_path = os.path.join(current_dir, error_log_name)
                    os.rename(log_file, error_log_path)
            except:
                pass
            
            yield f"data: {json.dumps({'error': f'Search failed with return code {return_code}'})}\n\n"
            
    except Exception as e:
        yield f"data: {json.dumps({'error': f'Exception during search: {str(e)}'})}\n\n"


def parse_progress_content(line):
    """Parse a single line of progress content and return structured progress information"""
    line = line.strip()
    
    if not line:
        return None
    
    # Model initialization
    if 'Using model:' in line:
        return {'type': 'progress', 'message': line, 'stage': 'model_init'}
    
    # Iteration progress
    if 'Iteration' in line and '/' in line:
        return {'type': 'progress', 'message': line, 'stage': 'iteration'}
    
    # Command selection
    if line.startswith('COMMAND:'):
        command = line.replace('COMMAND: ', '')
        return {'type': 'progress', 'message': f'Executing: {command}', 'stage': 'command'}
    
    # Search progress
    if 'Searching over entire corpus' in line:
        return {'type': 'progress', 'message': 'Searching through research documents...', 'stage': 'searching'}
    
    # Document processing
    if 'Added' in line and 'documents' in line and 'tokens' in line:
        return {'type': 'progress', 'message': line, 'stage': 'processing'}
    
    # Results ready
    if 'SEARCH results:' in line:
        return {'type': 'progress', 'message': 'Search completed, analyzing results...', 'stage': 'analyzing'}
    
    if 'BROWSE results:' in line:
        return {'type': 'progress', 'message': 'Browsing documents for detailed information...', 'stage': 'browsing'}
    
    if 'OUTPUT results:' in line:
        return {'type': 'progress', 'message': 'Generating final response...', 'stage': 'finalizing'}
    
    return None


def execute_documentation_search(query, model, library):
    """Execute the documentation searcher Python script"""
    # Get the current working directory
    current_dir = os.getcwd()
    # ATRP_Databank is in the parent directory
    atrp_databank_dir = os.path.join(os.path.dirname(current_dir), 'ATRP_Databank')
    
    # Create a unique log file for this search
    import datetime
    timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    logs_dir = os.path.join(current_dir, "logs")
    log_file = os.path.join(logs_dir, f"search_progress_{timestamp}.log")
    
    # Ensure logs directory exists
    os.makedirs(logs_dir, exist_ok=True)
    
    # Write initial log header with query information
    try:
        with open(log_file, 'w', encoding='utf-8') as f:
            f.write("=" * 80 + "\n")
            f.write("ATRP DOCUMENTATION SEARCH LOG\n")
            f.write("=" * 80 + "\n")
            f.write(f"Timestamp: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write(f"Query: {query}\n")
            f.write(f"Model: {model}\n")
            f.write(f"Library: {library}\n")
            f.write("=" * 80 + "\n\n")
    except Exception as e:
        print(f"Warning: Could not initialize log file: {e}")
    
    try:
        # Check if ATRP_Databank directory exists
        if not os.path.exists(atrp_databank_dir):
            return {
                'success': False,
                'error': 'ATRP_Databank directory not found'
            }
        
        # Create the command with output redirection to log file (append mode)
        # Source conda and activate environment, then run the Python script
        command = f"""
        source /opt/anaconda3/etc/profile.d/conda.sh && \
        cd "{atrp_databank_dir}" && \
        conda activate atrp && \
        python documentation_searcher_with_apikey.py \
            --library "{library}" \
            --query "{query}" \
            --model "{model}" \
            --api-key "$GEMINI_API_KEY" 2>&1 | tee -a "{log_file}"
        """
        
        print(f"Starting documentation search...")
        print(f"Monitor progress with: tail -f {log_file}")
        print(f"Query: {query}")
        print(f"Model: {model}")
        print(f"Library: {library}")
        
        # Execute the command
        result = subprocess.run(
            command,
            shell=True,
            capture_output=True,
            text=True,
            timeout=300  # 5 minute timeout
        )
        
        if result.returncode == 0:
            # Read the full output from the log file
            try:
                with open(log_file, 'r', encoding='utf-8') as f:
                    full_output = f.read()
                
                # Save the log file with a descriptive name in the logs folder
                saved_log_name = f"search_result_{timestamp}.log"
                saved_log_path = os.path.join(logs_dir, saved_log_name)
                try:
                    os.rename(log_file, saved_log_path)
                    print(f"Search log saved as: {saved_log_name}")
                except:
                    print(f"Warning: Could not rename log file to {saved_log_name}")
                
                return {
                    'success': True,
                    'output': full_output,
                    'stderr': result.stderr
                }
            except Exception as e:
                print(f"Warning: Could not read log file {log_file}: {e}")
                return {
                    'success': True,
                    'output': result.stdout,
                    'stderr': result.stderr
                }
        else:
            # On error, keep the log file for debugging
            try:
                if os.path.exists(log_file):
                    error_log_name = f"search_error_{timestamp}.log"
                    error_log_path = os.path.join(current_dir, error_log_name)
                    os.rename(log_file, error_log_path)
                    print(f"Error log saved as: {error_log_name}")
            except:
                pass
                
            return {
                'success': False,
                'error': f'Command failed with return code {result.returncode}. Error: {result.stderr}'
            }
            
    except subprocess.TimeoutExpired:
        # On timeout, keep the log file for debugging
        try:
            if os.path.exists(log_file):
                timeout_log_name = f"search_timeout_{timestamp}.log"
                timeout_log_path = os.path.join(current_dir, timeout_log_name)
                os.rename(log_file, timeout_log_path)
                print(f"Timeout log saved as: {timeout_log_name}")
        except:
            pass
            
        return {
            'success': False,
            'error': 'Command timed out after 5 minutes'
        }
    except Exception as e:
        return {
            'success': False,
            'error': f'Exception executing command: {str(e)}'
        }


def parse_search_output(output):
    """Parse the output from the documentation searcher and format it for display"""
    if not output.strip():
        return "<p>No output received from the search.</p>"
    
    # Split the output into lines
    lines = output.strip().split('\n')
    
    # Look for the actual search results by finding the "OUTPUT results:" section
    content_started = False
    content_lines = []
    
    for line in lines:
        if 'OUTPUT results:' in line:
            content_started = True
            continue
        elif content_started:
            content_lines.append(line)
    
    # If we found the output section, use it; otherwise use the full output
    if content_lines:
        content = '\n'.join(content_lines)
    else:
        content = output
    
    # Remove duplicate content by finding the second occurrence of the first line
    content = remove_duplicate_content(content)
    
    # Parse and format the content using the enhanced Markdown parser
    return parse_markdown_content(content)


def remove_duplicate_content(content):
    """Remove duplicated content by finding the first line and its second occurrence"""
    if not content.strip():
        return content
    
    lines = content.strip().split('\n')
    if len(lines) <= 1:
        return content
    
    print(f"🔧 Deduplication input: {len(lines)} lines")
    
    # Get the first non-empty line
    first_line = None
    first_line_index = -1
    for i, line in enumerate(lines):
        if line.strip():
            first_line = line.strip()
            first_line_index = i
            break
    
    if first_line is None:
        return content
    
    print(f"🔧 First line found at index {first_line_index}: '{first_line[:100]}...'")
    
    # Look for the second occurrence of the first line
    second_occurrence_index = -1
    for i in range(first_line_index + 1, len(lines)):
        if lines[i].strip() == first_line:
            second_occurrence_index = i
            print(f"🔧 DUPLICATE found at index {i}! Truncating from {len(lines)} to {len(lines) - i} lines")
            break
    
    # If we found a second occurrence, keep everything from that point onward
    if second_occurrence_index != -1:
        deduplicated_lines = lines[second_occurrence_index:]
        return '\n'.join(deduplicated_lines)
    
    # No duplicates found, returning original content
    # No duplication found, return original content
    return content


def parse_markdown_content(content):
    """Enhanced parser to handle Markdown formatting including headers, tables, and nested lists"""
    import re
    
    # Internal processing - markdown parsing
    
    # First, clean up all backticks from the content
    content = re.sub(r'`([^`]*)`', r'\1', content)  # Remove backticks but keep content
    content = re.sub(r'```', '', content)  # Remove triple backticks
    
    lines = content.strip().split('\n')
    html_lines = []
    in_table = False
    table_headers = []
    list_stack = []  # Track nested list levels
    
    print(f"Total lines to process: {len(lines)}")
    table_lines_found = [i for i, line in enumerate(lines) if '|' in line]
    print(f"Lines with pipes: {table_lines_found[:10]}...")  # Show first 10
    
    i = 0
    while i < len(lines):
        original_line = lines[i]
        line = lines[i].strip()
        
        # Skip empty lines (don't add line breaks - let CSS handle spacing)
        if not line:
            i += 1
            continue
        
        # Handle headers (### or ####)
        elif line.startswith('####'):
            close_all_lists(html_lines, list_stack)
            close_table_if_open(html_lines, in_table)
            in_table = False
            header_text = line.replace('####', '').strip()
            html_lines.append(f'<h4>{format_inline_markdown(header_text)}</h4>')
        elif line.startswith('###'):
            close_all_lists(html_lines, list_stack)
            close_table_if_open(html_lines, in_table)
            in_table = False
            header_text = line.replace('###', '').strip()
            html_lines.append(f'<h3>{format_inline_markdown(header_text)}</h3>')
        elif line.startswith('##'):
            close_all_lists(html_lines, list_stack)
            close_table_if_open(html_lines, in_table)
            in_table = False
            header_text = line.replace('##', '').strip()
            html_lines.append(f'<h2>{format_inline_markdown(header_text)}</h2>')
        elif line.startswith('#'):
            close_all_lists(html_lines, list_stack)
            close_table_if_open(html_lines, in_table)
            in_table = False
            header_text = line.replace('#', '').strip()
            html_lines.append(f'<h1>{format_inline_markdown(header_text)}</h1>')
        
        # Handle tables (pipe-separated, space-separated, or mixed)
        elif (('|' in line and (line.strip().startswith('Entry') or line.strip().startswith('|') or 
              (len(line.split('|')) >= 3 and not in_table))) or
              (line.strip().startswith('Entry') and len(line.split()) >= 3) or
              (in_table and '|' in line and len(line.split()) >= 3 and not line.startswith('*') and not line.startswith('-'))):
            close_all_lists(html_lines, list_stack)
            if not in_table:
                # Start of table - this is the header row
                in_table = True
                if '|' in line:
                    if line.strip().startswith('|'):
                        table_headers = [cell.strip() for cell in line.split('|')[1:-1]]
                    else:
                        table_headers = [cell.strip() for cell in line.split('|')]
                else:
                    # Space-separated table
                    table_headers = [cell.strip() for cell in line.split()]
                
                html_lines.append('<table class="data-table">')
                html_lines.append('<thead>')
                html_lines.append('<tr>')
                for header in table_headers:
                    html_lines.append(f'<th>{format_inline_markdown(header)}</th>')
                html_lines.append('</tr>')
                html_lines.append('</thead>')
                html_lines.append('<tbody>')
                
                # Skip the separator line (| :--- | :--- | etc. or === or |---------|)
                if i + 1 < len(lines):
                    next_line = lines[i + 1].strip()
                    is_separator = all(c in '|-: ' for c in next_line)
                    if ('===' in next_line or ':---' in next_line or 
                        (next_line.startswith('|') and ':---' in next_line) or
                        is_separator):
                        i += 1
            else:
                # Table data row
                if '|' in line:
                    if line.strip().startswith('|'):
                        cells = [cell.strip() for cell in line.split('|')[1:-1]]
                    else:
                        cells = [cell.strip() for cell in line.split('|')]
                else:
                    # Space-separated data
                    cells = [cell.strip() for cell in line.split()]
                
                # Only add rows with actual data (not separator lines)
                # Check if this is a separator line (contains only dashes, pipes, colons, spaces)
                is_separator = all(c in '|-: ' for c in line.strip())
                
                if not ('===' in line or ':---' in line or is_separator) and any(cell.strip() for cell in cells):
                    html_lines.append('<tr>')
                    for cell in cells:
                        html_lines.append(f'<td>{format_inline_markdown(cell)}</td>')
                    html_lines.append('</tr>')
        
        # Handle bullet points with proper nesting
        elif line.startswith('- ') or line.startswith('* '):
            close_table_if_open(html_lines, in_table)
            in_table = False
            
            # Calculate indentation level
            indent_level = (len(original_line) - len(original_line.lstrip())) // 4
            bullet_text = line[2:].strip()
            
            # Manage nested lists
            manage_list_nesting(html_lines, list_stack, indent_level)
            
            html_lines.append(f'<li>{format_inline_markdown(bullet_text)}</li>')
        
        # Regular paragraphs
        else:
            close_all_lists(html_lines, list_stack)
            close_table_if_open(html_lines, in_table)
            in_table = False
            
            formatted_line = format_inline_markdown(line)
            html_lines.append(f'<p>{formatted_line}</p>')
        
        i += 1
    
    # Close any remaining open structures
    close_all_lists(html_lines, list_stack)
    close_table_if_open(html_lines, in_table)
    
    result_html = '\n'.join(html_lines)
    return result_html


def close_table_if_open(html_lines, in_table):
    """Close table if it's currently open"""
    if in_table:
        html_lines.append('</tbody>')
        html_lines.append('</table>')


def close_all_lists(html_lines, list_stack):
    """Close all open lists"""
    while list_stack:
        html_lines.append('</ul>')
        list_stack.pop()


def manage_list_nesting(html_lines, list_stack, current_level):
    """Manage nested list structure based on indentation level"""
    # Close lists that are deeper than current level
    while len(list_stack) > current_level + 1:
        html_lines.append('</ul>')
        list_stack.pop()
    
    # Open new lists if we're going deeper
    while len(list_stack) <= current_level:
        if len(list_stack) == 0:
            html_lines.append('<ul class="level-0">')
        else:
            html_lines.append('<ul class="nested-list">')
        list_stack.append(len(list_stack))


def format_inline_markdown(text):
    """Format inline Markdown elements like bold, italic, and links"""
    import re
    import os
    
    # FRESH SOURCE PARSING - APPLY HERE WHERE IT'S ACTUALLY CALLED
    def process_sources(text):
        """Find any parentheses containing filenames and convert to source links"""
        
        # Look for any parentheses that contain what looks like filenames
        def replace_with_source(match):
            content = match.group(1).strip()
            
            # Split by commas to handle multiple files
            files = [f.strip() for f in content.split(',')]
            clean_files = []
            
            for file in files:
                # Remove common prefixes
                file = re.sub(r'^(Source:\s*|source:\s*|from\s*|ref:\s*)', '', file, flags=re.IGNORECASE)
                file = file.strip()
                
                # Remove quotes
                file = re.sub(r'^["\']|["\']$', '', file)
                file = file.strip()
                
                # Unescape underscores
                file = file.replace('\\_', '_')
                
                # Check if this looks like a filename
                if (file and 
                    (file.endswith('.txt') or file.endswith('.pdf') or file.endswith('.doc') or 
                     file.endswith('.docx') or file.endswith('.md') or file.endswith('.csv') or 
                     file.endswith('.json') or '_annotations' in file)):
                    
                    # Extract just the filename if it's a path
                    filename = os.path.basename(file)
                    if filename:
                        clean_files.append(filename)
                    else:
                        clean_files.append(file)
            
            # If we found any files, replace with source link
            if clean_files:
                sources_display = ', '.join(clean_files)
                return f'<span class="source-tooltip" data-tooltip="{sources_display}">(source)</span>'
            else:
                return match.group(0)  # Return original
        
        # Also handle standalone file paths
        def replace_standalone_path(match):
            path = match.group(0)
            filename = os.path.basename(path)
            if filename:
                return f'<span class="source-tooltip" data-tooltip="{filename}">(source)</span>'
            return path
        
        # Replace standalone file paths first
        text = re.sub(r'/(?:Users|home)/[^,\s]+\.(?:txt|pdf|docx|doc|md|csv|json)', replace_standalone_path, text)
        
        # Then replace parentheses with potential filenames
        text = re.sub(r'\(([^)]+)\)', replace_with_source, text)
        
        return text
    
    # Process sources first
    text = process_sources(text)
    
    # Convert **text** to <strong>text</strong>
    text = re.sub(r'\*\*([^*]+)\*\*', r'<strong>\1</strong>', text)
    # Convert *text* to <em>text</em> (but be careful not to affect bullet points)
    text = re.sub(r'(?<!\*)\*([^*]+)\*(?!\*)', r'<em>\1</em>', text)
    
    # Handle subscripts (e.g., H₂O, CO₂)
    text = re.sub(r'([A-Za-z])₂', r'\1<sub>2</sub>', text)
    text = re.sub(r'([A-Za-z])₃', r'\1<sub>3</sub>', text)
    text = re.sub(r'([A-Za-z])₄', r'\1<sub>4</sub>', text)
    text = re.sub(r'([A-Za-z])₅', r'\1<sub>5</sub>', text)
    text = re.sub(r'([A-Za-z])₆', r'\1<sub>6</sub>', text)
    
    return text

if __name__ == '__main__':
    app.run(debug=True, port=5001)