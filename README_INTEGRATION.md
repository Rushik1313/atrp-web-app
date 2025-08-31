# ATRP Webapp with Conversational Document Search Integration

This webapp now includes integration with the conversational document search system from the ATRP_Databank repository.

## 🚀 New Features

### Conversational AI Mode
- **Smart Strategy Decision**: Automatically chooses between memory-only, vector search, or hybrid approaches
- **Context Awareness**: Maintains conversation history and context across searches
- **Intelligent Follow-ups**: Handles natural language follow-up questions
- **Real-time Streaming**: Live progress updates during conversational searches

### API Endpoints

#### Conversational Search
- `GET /api/conversational/search` - Perform conversational document search
- `GET /api/conversational/stream` - Stream conversational search progress
- `GET /api/conversational/context` - Get current conversation context
- `GET /api/conversational/clear` - Clear conversation history

#### Standard Search (Existing)
- `GET /api/search` - Perform standard document search
- `GET /api/search/stream` - Stream standard search progress

## 🛠️ Setup Requirements

### 1. Dependencies
The conversational system requires additional dependencies from the ATRP_Databank:

```bash
# Install ATRP_Databank dependencies
cd ATRP_Databank
pip install -r requirements.txt

# Install additional dependencies for conversational system
pip install google-generativeai numpy redis requests
```

### 2. Environment Variables
```bash
# Required for document search
export GEMINI_API_KEY="your_gemini_api_key"

# Optional for web search
export GOOGLE_API_KEY="your_google_api_key"
export GOOGLE_CSE_ID="your_custom_search_engine_id"

# Redis configuration
export REDIS_HOST="localhost"
export REDIS_PORT="6379"
```

### 3. Research Corpus
The system expects research data in the ATRP_Databank directory:
- Research documents organized by year (1999, 2015-2024)
- Redis corpus with embeddings
- Proper corpus configuration

## 🎯 How to Use

### Web Interface
1. **Access the webapp**: http://127.0.0.1:5001
2. **Select Mode**: Choose between "Standard Search" or "Conversational AI"
3. **Enter Query**: Type your research question
4. **Choose Parameters**: Select model and year
5. **Get Results**: View formatted results with source citations

### Conversational Mode Examples

#### Initial Search
```
Query: "What has HC done in 2024?"
Strategy: Vector Search
Result: Comprehensive research summary with publications and projects
```

#### Follow-up Questions
```
Query: "What about the catalyst?"
Strategy: Memory Only (uses previous context)
Result: Contextual response based on previous search
```

#### New Topic
```
Query: "What if we try with different monomers?"
Strategy: Hybrid (combines context + fresh search)
Result: Combined information from previous context and new search
```

## 🔧 Technical Integration

### File Structure
```
atrp_webapp/
├── app.py                                    # Main Flask application
├── templates/
│   └── index.html                           # Web interface with mode toggle
├── backend/
│   └── documentation_searcher_with_apikey.py # Original search engine
└── README_INTEGRATION.md                    # This file

ATRP_Databank/
├── conversational_doc_search_gemini.py      # Conversational system
├── documentation_searcher_with_apikey.py    # Core search engine
└── setup.sh                                 # Setup script
```

### Integration Points

#### 1. Flask App (`app.py`)
- Added conversational system imports
- New API endpoints for conversational search
- Global conversational system instance
- Automatic initialization on startup

#### 2. Web Interface (`templates/index.html`)
- Added "Mode" dropdown with Standard/Conversational options
- New JavaScript functions for conversational search
- Real-time streaming support for conversational mode
- Fallback to regular API if streaming fails

#### 3. Conversational System
- Integrated `ATRPDocSearchSystem` class
- Strategy decision making (memory-only, vector search, hybrid)
- Context management and conversation history
- Web search integration (if configured)

## 🚨 Current Limitations

### Missing Components
1. **Research Corpus**: ATRP_Databank directory needs to be populated with research data
2. **API Keys**: GEMINI_API_KEY and optional web search keys need to be configured
3. **Redis Setup**: Corpus data needs to be loaded into Redis
4. **Dependencies**: Some ATRP_Databank dependencies may need manual installation

### Error Handling
- The system gracefully falls back to standard search if conversational mode is unavailable
- Clear error messages indicate what's missing
- Web interface continues to work with standard search functionality

## 🔄 Next Steps

### To Enable Full Functionality
1. **Set up API keys**:
   ```bash
   export GEMINI_API_KEY="your_key_here"
   ```

2. **Install ATRP_Databank dependencies**:
   ```bash
   cd ATRP_Databank
   pip install -r requirements.txt
   ```

3. **Set up research corpus**:
   - Follow ATRP_Databank setup instructions
   - Load research data into Redis
   - Configure corpus paths

4. **Test conversational mode**:
   - Access webapp at http://127.0.0.1:5001
   - Select "Conversational AI" mode
   - Try example queries

## 📊 API Response Format

### Conversational Search Response
```json
{
  "success": true,
  "content": "Formatted search results...",
  "strategy": "vector_search|memory_only|hybrid"
}
```

### Streaming Response
```json
{
  "status": "Searching documents using vector_search strategy...",
  "strategy": "vector_search",
  "content": "Final results..."
}
```

## 🎉 Benefits of Integration

1. **Enhanced User Experience**: Natural language interaction
2. **Intelligent Context**: Maintains conversation history
3. **Smart Strategy**: Automatically chooses best search approach
4. **Seamless Integration**: Works alongside existing standard search
5. **Real-time Feedback**: Live progress updates
6. **Fallback Support**: Graceful degradation if conversational mode unavailable

The integration provides a powerful conversational interface while maintaining all existing functionality of the ATRP webapp. 