import tiktoken
import re
import os
import json
import uuid
import redis
from typing import List, Optional
import numpy as np
import requests
import sys

# Add scientificOS to path for almond imports
sys.path.append('scientificOS')

# Add GitGraphia to path for gitgraphia imports
sys.path.append('GitGraphia')

# Create a temporary llms module to break circular import
import types
import sys

# Create a minimal Generator class to break the circular dependency
class TempGenerator:
    def __init__(self, *args, **kwargs):
        # Store the arguments for later
        self._args = args
        self._kwargs = kwargs
        self._initialized = False
    
    def __getattr__(self, name):
        # Lazy initialization when first accessed
        if not self._initialized:
            from almond.llms.base import Generator as RealGenerator
            self._real_generator = RealGenerator(*self._args, **self._kwargs)
            self._initialized = True
        return getattr(self._real_generator, name)

# Create temporary llms module
llms_module = types.ModuleType('llms')
llms_module.Generator = TempGenerator
sys.modules['llms'] = llms_module

# Now import almond
import almond
from almond.tools.search.base import (
    BaseSearcher
)
from almond.tools.search.docs_config import docs_config
from almond.llms import extract_tags
from almond.llms import Generator
from almond.llms.structure import Score
from almond.tools.search.utils import vect_search
from almond.llms.message_utils import get_image_content

# Tools from gitgraphia
from gitgraphia.formatter.corpus import RedisCorpus as Corpus

def get_voyage_embedding(text: str) -> List[float]:
    """Get embedding using Voyage API to match corpus embeddings"""
    try:
        voyage_api_key = os.environ.get('VOYAGE_API_KEY')
        if not voyage_api_key:
            raise ValueError("VOYAGE_API_KEY environment variable not set")
        
        url = "https://api.voyageai.com/v1/embeddings"
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {voyage_api_key}"
        }
        data = {
            "input": [text],
            "model": "voyage-3-large"
        }
        
        response = requests.post(url, headers=headers, json=data)
        response.raise_for_status()
        
        result = response.json()
        return result["data"][0]["embedding"]
        
    except Exception as e:
        print(f"⚠️  Warning: Could not get Voyage embedding: {e}")
        print("⚠️  Falling back to Gemini embedding (may cause dimension mismatch)")
        return None

# Chuck the text between the line indices
def chunk_text_by_indices(text, indices):
    lines = text.split('\n')
    chunks = []
    
    # Add the end of the text as the final index if not already included
    if indices[-1] != len(lines):
        indices = indices + [len(lines)]
    
    # Create chunks from each index to the next
    for i in range(len(indices)-1):
        start_idx = indices[i]
        end_idx = indices[i+1]
        chunk = '\n'.join(lines[start_idx:end_idx])
        chunks.append(chunk)
    
    return chunks

def get_indices(text, annotation_lines):
    line_indices = []
    all_lines = text.split('\n')
    for annotation_line in annotation_lines:
        idx = all_lines.index(annotation_line)
        line_indices.append(idx)
    return line_indices

def detect_multiple_years(library_param: str) -> List[str]:
    """
    Detect if multiple years are mentioned in the library parameter.
    Returns a list of library names if multiple years detected, else returns [library_param]
    """
    # Pattern 1: Comma-separated libraries (e.g., "2024_research,2021_research")
    if ',' in library_param:
        return [lib.strip() for lib in library_param.split(',')]
    
    # Pattern 2: Year ranges or multiple years mentioned (e.g., "2021-2024_research", "2021_2024_research")
    year_patterns = [
        r'(\d{4})[_\-](\d{4})_research',  # 2021-2024_research or 2021_2024_research
        r'(\d{4})[_\-](\d{4})',          # 2021-2024 or 2021_2024
    ]
    
    for pattern in year_patterns:
        match = re.search(pattern, library_param)
        if match:
            start_year = int(match.group(1))
            end_year = int(match.group(2))
            libraries = []
            for year in range(start_year, end_year + 1):
                libraries.extend([f"{year}_research", f"{year}_research_corpus"])
            return libraries
    
    # Pattern 3: Check for multiple year mentions in the string
    years = re.findall(r'\b(20\d{2})\b', library_param)
    if len(years) > 1:
        libraries = []
        for year in set(years):  # Remove duplicates
            libraries.extend([f"{year}_research", f"{year}_research_corpus"])
        return libraries
    
    # Single library - return as is
    return [library_param]

def get_available_corpus_names() -> List[str]:
    """Get available corpus names from Redis"""
    try:
        r = redis.Redis(
            host=os.environ.get('REDIS_HOST', 'localhost'),
            port=int(os.environ.get('REDIS_PORT', 6379)),
            password=os.environ.get('REDIS_PASSWORD'),
            decode_responses=True
        )
        r.ping()
        # Get ALL keys first
        all_keys = r.keys('*')
        # Searching Redis for corpus keys
        
        # Filter for corpus-related keys
        corpus_keys = []
        for key in all_keys:
            if (
                'corpus' in key.lower() or 
                'research' in key.lower() or
                any(year in key for year in ['2021', '2022', '2023', '2024'])
            ):
                corpus_keys.append(key)
        
        # Found corpus-related keys in Redis
        
        return corpus_keys
    except Exception as e:
        print(f"⚠️  Warning: Could not get corpora from Redis: {e}")
        return []

class DocumentationSearcher(BaseSearcher):
    def __init__(
        self,
        config,
        api_key=None
    ):
        # Store API key for later use
        self.api_key = api_key
        
        # Set environment variables for the API key before initializing parent
        if api_key:
            if 'gemini' in config.get('model', '').lower():
                os.environ['GOOGLE_API_KEY'] = api_key
                os.environ['GEMINI_API_KEY'] = api_key
                # Also set OPENAI_API_KEY as fallback since the almond library checks this first
                os.environ['OPENAI_API_KEY'] = api_key
            elif 'claude' in config.get('model', '').lower():
                os.environ['ANTHROPIC_API_KEY'] = api_key
            else:
                os.environ['OPENAI_API_KEY'] = api_key
        
        super().__init__(config=config)
        self.library = None
        self._temp_corpus_name = None  # Track temporary corpus for cleanup
        self._combined_corpus = None
        self._is_multi_year = False
        self.current = None  # Store the current corpus being searched
        self.categories = []  # Store available categories

    def _initialize_generator(self, model=None):
        """Initialize generator with API key override if provided"""
        # Set API key in environment temporarily if provided via parameter
        original_api_key = None
        if self.api_key:
            original_api_key = os.environ.get('GEMINI_API_KEY')
            os.environ['GEMINI_API_KEY'] = self.api_key
        
        try:
            # Create generator with specified model and higher token limits for complex queries
            if model:
                generator = Generator(model=model, max_tokens=8000, silent=True)
            else:
                generator = Generator(model=self.config.get('model', 'gemini-2.5-flash'), max_tokens=8000, silent=True)
        finally:
            # Restore original API key if we modified it
            if self.api_key and original_api_key is not None:
                os.environ['GEMINI_API_KEY'] = original_api_key
            elif self.api_key and original_api_key is None:
                # Remove the temporarily set key
                if 'GEMINI_API_KEY' in os.environ:
                    del os.environ['GEMINI_API_KEY']
        
        return generator

    def _load_corpus_single(self, library):
        """Load single corpus"""
        corpus = Corpus(None, name=library, embedding_model=self.config['embedding_model'])
        try:
            corpus.load_corpus(name=library + '_categorized')
            corpus.update()
        except:
            try:
                corpus.load_corpus(name=library)
                corpus.update()
            except:
                # Try without '_corpus' suffix if it exists
                clean_name = library.replace('_corpus', '')
                corpus.load_corpus(name=clean_name)
                corpus.update()
        return corpus

    def _create_temporary_combined_corpus(self, libraries: List[str]) -> Optional[Corpus]:
        """
        Create a temporary combined corpus from multiple libraries in Redis
        Returns the combined corpus or None if failed
        """
        print(f"🔗 Combining {len(libraries)} corpora temporarily in Redis...")
        
        # Generate unique temporary corpus name
        temp_id = str(uuid.uuid4())[:8]
        temp_corpus_name = f"temp_combined_{temp_id}"
        self._temp_corpus_name = temp_corpus_name
        
        available_corpora = get_available_corpus_names()
        print(f"📋 Available corpus keys in Redis: {len(available_corpora)} found")
        if len(available_corpora) <= 10:  # Only show if reasonable number
            for corpus in sorted(available_corpora)[:10]:
                print(f"  - {corpus}")
        
        loaded_corpora_data = []
        
        r = redis.Redis(
            host=os.environ.get('REDIS_HOST', 'localhost'),
            port=int(os.environ.get('REDIS_PORT', 6379)),
            password=os.environ.get('REDIS_PASSWORD'),
            decode_responses=True
        )
        
        # Load individual corpora data from Redis
        for lib in libraries:
            try:
                # Try different possible names for the library
                possible_names = [
                    lib,
                    lib + '_corpus', 
                    lib + '_categorized',
                    lib + '_categorized_corpus',
                    lib + '_research',
                    lib + '_research_corpus'
                ]
                
                print(f"🔍 Looking for corpus '{lib}' with possible names: {possible_names}")
                
                corpus_loaded = False
                for name in possible_names:
                    if name in available_corpora:
                        try:
                            print(f"  📥 Attempting to load {name}...")
                            # Load corpus data directly from Redis
                            corpus_json = r.get(name)
                            if corpus_json:
                                corpus_data = json.loads(corpus_json)
                                if isinstance(corpus_data, dict) and len(corpus_data) > 0:
                                    loaded_corpora_data.append((name, corpus_data))
                                    print(f"  ✅ Loaded {name}: {len(corpus_data)} documents")
                                    corpus_loaded = True
                                    break
                                else:
                                    print(f"  ⚠️  {name} exists but has no valid data")
                            else:
                                print(f"  ⚠️  {name} exists but is empty")
                        except Exception as e:
                            print(f"  ⚠️  Failed to load {name}: {e}")
                            continue
                    else:
                        print(f"  ❌ {name} not found in Redis")
                
                if not corpus_loaded:
                    print(f"  ❌ Could not load any variant of {lib}")
                    
            except Exception as e:
                print(f"  ❌ Error loading {lib}: {e}")
        
        if not loaded_corpora_data:
            print("❌ No corpora could be loaded for combination")
            print("💡 Available corpora:")
            for corpus in sorted(available_corpora)[:20]:  # Show more for debugging
                print(f"   - {corpus}")
            return None
        
        print(f"📊 Successfully loaded {len(loaded_corpora_data)} corpora from Redis")
        
        # Combine all corpora data
        combined_corpus_data = {}
        doc_id_counter = 0
        
        for lib_name, corpus_data in loaded_corpora_data:
            for doc_id, doc_data in corpus_data.items():
                # Create new unique document ID to avoid conflicts
                new_doc_id = f"{lib_name}_{doc_id_counter}"
                combined_corpus_data[new_doc_id] = doc_data
                doc_id_counter += 1
        
        # Save temporary combined corpus to Redis
        try:
            combined_json = json.dumps(combined_corpus_data)
            r.set(temp_corpus_name, combined_json)
            print(f"💾 Temporary combined corpus saved to Redis as '{temp_corpus_name}'")
            print(f"✅ Combined corpus ready: {len(combined_corpus_data)} total documents")
            
            # Create and load the combined corpus object
            combined_corpus = Corpus(None, name=temp_corpus_name, embedding_model=self.config['embedding_model'])
            
            # Manually set the corpus data instead of loading from Redis
            # This bypasses the GitGraphia loading mechanism that might be causing issues
            combined_corpus.corpus = combined_corpus_data
            combined_corpus.name = temp_corpus_name
            
            # Manually create the required attributes
            combined_corpus.doc_paths = []
            combined_corpus.summaries = []
            combined_corpus.embedded_summaries = []
            
            # Debug: Check what keys are available in the first document
            if combined_corpus_data:
                sample_doc = next(iter(combined_corpus_data.values()))
                print(f"🔍 Sample document keys: {list(sample_doc.keys())}")
                
                # Look for embedding keys
                embedding_keys = [k for k in sample_doc.keys() if 'embed' in k.lower()]
                print(f"🔍 Found embedding-related keys: {embedding_keys}")
            
            for doc_data in combined_corpus_data.values():
                if 'file_path' in doc_data:
                    combined_corpus.doc_paths.append(doc_data['file_path'])
                if 'summary' in doc_data:
                    combined_corpus.summaries.append(doc_data['summary'])
                
                # Try different possible embedding key names
                embedding_found = False
                for embed_key in ['voyage_embedding', 'summary_embedding', 'embedding', 'embeddings', 'summary_embeddings']:
                    if embed_key in doc_data:
                        combined_corpus.embedded_summaries.append(doc_data[embed_key])
                        embedding_found = True
                        break
                
                if not embedding_found:
                    # If no embedding found for this document, append None or empty array
                    print(f"⚠️  No embedding found for document: {doc_data.get('file_path', 'unknown')}")
                    # Don't break - continue processing other documents
            
            # Convert embedded_summaries to numpy array if we have embeddings
            if combined_corpus.embedded_summaries:
                import numpy as np
                combined_corpus.embedded_summaries = np.array(combined_corpus.embedded_summaries)
                print(f"📊 Created embeddings matrix: {combined_corpus.embedded_summaries.shape}")
            else:
                print("⚠️  No embeddings found in combined corpus")
            
            print(f"📋 Combined corpus structure:")
            print(f"  - Documents: {len(combined_corpus.corpus)}")
            print(f"  - Doc paths: {len(combined_corpus.doc_paths)}")
            print(f"  - Summaries: {len(combined_corpus.summaries)}")
            print(f"  - Embeddings: {len(combined_corpus.embedded_summaries) if hasattr(combined_corpus.embedded_summaries, '__len__') else 'N/A'}")
            
            return combined_corpus
            
        except Exception as e:
            print(f"❌ Error creating temporary combined corpus: {e}")
            import traceback
            traceback.print_exc()
            return None

    def _cleanup_temporary_corpus(self):
        """Clean up temporary combined corpus from Redis"""
        if self._temp_corpus_name:
            try:
                r = redis.Redis(
                    host=os.environ.get('REDIS_HOST', 'localhost'),
                    port=int(os.environ.get('REDIS_PORT', 6379)),
                    password=os.environ.get('REDIS_PASSWORD'),
                    decode_responses=True
                )
                r.delete(self._temp_corpus_name)
                print(f"🧹 Cleaned up temporary corpus '{self._temp_corpus_name}'")
                self._temp_corpus_name = None
            except Exception as e:
                print(f"⚠️  Warning: Could not clean up temporary corpus: {e}")

    def _load_corpus(self, name=None, library=None):
        """Override parent's _load_corpus to handle multi-year searches"""
        try:
            # If we already have a combined corpus prepared, use it
            if self._is_multi_year and self._combined_corpus:
                print(f"🔄 Using pre-prepared combined corpus with {len(self._combined_corpus.corpus)} documents")
                return self._combined_corpus
            
            # Check if this is a request for our temporary corpus
            if library and library == self._temp_corpus_name and self._combined_corpus:
                print(f"🔄 Returning temporary combined corpus: {library}")
                return self._combined_corpus
            
            # For single library, load it
            if name:
                library_name = name
            elif library:
                library_name = library
            else:
                raise ValueError("Either name or library must be provided")
            
            # Clean up the library name
            if '_corpus' in library_name:
                library_name = library_name.replace('_corpus', '')
            
            # Load the corpus using GitGraphia
            corpus = Corpus(None, name=library_name, embedding_model=self.config['embedding_model'])
            try:
                corpus.load_corpus(name=library_name + '_categorized')
                corpus.update()
            except:
                try:
                    corpus.load_corpus(name=library_name)
                    corpus.update()
                except:
                    # Try without '_corpus' suffix if it exists
                    clean_name = library_name.replace('_corpus', '')
                    corpus.load_corpus(name=clean_name)
                    corpus.update()

            # Set categories if available
            try:
                categories = [i['categories'] for i in corpus.corpus.values()]
                flattened_categories = [item for sublist in categories for item in sublist]
                self.categories = list(set(flattened_categories))
            except:
                self.categories = []
            
            return corpus
                
        except Exception as e:
            print(f"❌ Error in _load_corpus: {e}")
            import traceback
            traceback.print_exc()
            raise e

    def _select_categories(self, input_str):
        """Select relevant categories for search"""
        if not self.categories:
            return []
        
        # Make a high-quality generator with higher token limits
        category_scorer = Generator(model='gemini-2.5-flash', max_tokens=8000, silent=True)
        messages = [
            {
                "role": "system",
                "content": f"""You are responsible for selecting the appropriate category(s) based on an input query. You will be given a category and an input.
You will return a relevance score between 0 and 1 based on how relevant the category is to the input.
"""
            }
        ]
        scores = []
        category_scores = {}
        for c in self.categories:
            messages_ = messages + [{'role': 'user', 'content': f'The category is: `{c}`\nThe input is: `{input_str}`\nWhat is the relevance score?'}]
            try:
                output = category_scorer.generate(messages_, response_format=Score)
                score = float(output['score'])
                scores.append(score)
                category_scores[c] = score
            except:
                category_scores[c] = 0.0
        
        # Sort the categories by score
        sorted_categories = sorted(category_scores.items(), key=lambda x: x[1], reverse=True)
        # Get a list of categories_to_search
        categories_to_search = [i[0] for i in sorted_categories if i[1] >= 0.8]
        if len(categories_to_search) == 0:
            categories_to_search = [sorted_categories[0][0]]
        cat_string = '\n'.join(categories_to_search)
        self.logger.tool(f"Selected categories:\n{cat_string}")
        return categories_to_search

    def search(self, input_str):
        """Implement the abstract search method from BaseSearcher"""
        name = self.library
        if name is None:
            return "No library specified for search."
        
        if '_corpus' in name:
            name = name.replace('_corpus', '')
        
        # Load the corpus
        try:
            self.current = self._load_corpus(name=name)
        except Exception as e:
            return f"Error loading corpus {name}: {e}"
        
        # Get embedding for the search query
        input_embedding = self.generator._embed_text(input_str)
        output = [f'`{name}` documentation search results:']
        
        if self.categories == []:
            self.logger.info('Searching over entire corpus ...')
            _, top_options = vect_search(input_embedding, self.current.embedded_summaries)
            docs_added = 0
            for idx in top_options:
                doc_path = self.current.doc_paths[idx]
                doc_summary = self.current.summaries[idx]
                output.append('\npath to document (to browse in more detail use this as an input): ' + doc_path)
                output.append('\nsummary of document: ' + doc_summary)
                output.append('-' * 150)
                current_token_count = len(self.generator.encoder.encode('\n'.join(output)))
                docs_added += 1
                if current_token_count > self.config['symbol_limit']:
                    break
            self.logger.tool(f"Added {docs_added} documents for entire corpus, {current_token_count} tokens")
        else:
            self.logger.info('Selecting categories to search ...')
            categories_to_search = self._select_categories(input_str)
            cat_string = '\n'.join(categories_to_search)
            added_paths = set()
            for category in categories_to_search:
                # Filter documents by category
                try:
                    embeddings, paths, summaries = self.current.filter(field='categories', value=category)
                    _, top_options = vect_search(input_embedding, embeddings)
                    _output = [f'\n\n`{name}` documentation search results for category `{category}`:']
                    added_for_category = 0
                    for idx in top_options:
                        doc_path = paths[idx]
                        doc_summary = summaries[idx]
                        if doc_path not in added_paths:
                            _output.append(f'\npath to document (to browse in more detail use this as an input): {doc_path}')
                            _output.append(f'\nsummary of document: {doc_summary}')
                            _output.append('-'*150)
                            current_token_count = len(self.generator.encoder.encode('\n'.join(_output)))
                            added_for_category += 1
                            if current_token_count > (self.config['symbol_limit'] / len(categories_to_search)):
                                break
                    self.logger.tool(f"Added {added_for_category} documents for category {category}")
                    output.append('\n'.join(_output))
                    output.append('-'*150)
                    added_paths.update(paths)
                except Exception as e:
                    self.logger.warning(f"Error searching category {category}: {e}")
                    continue

        return '\n'.join(output)

    def browse(self, input_str):
        """Implement the abstract browse method from BaseSearcher"""
        input_str = input_str.strip()
        try:
            if self.current is None:
                return "No corpus loaded for browsing."
            
            doc_idx = self.current.doc_paths.index(input_str)
            doc_list = [doc for doc in self.current.corpus.values()]
            
            # Handle different document structures
            doc = doc_list[doc_idx]
            if isinstance(doc, dict):
                if 'text' in doc:
                    doc_text = doc['text']
                else:
                    # If it's a dict but no 'text' key, convert to string
                    doc_text = str(doc)
            elif isinstance(doc, str):
                doc_text = doc
            else:
                doc_text = str(doc)
            
            # Handle images if present
            MAX_IMAGES = 100
            MAX_IMAGES_PER_DOC = MAX_IMAGES // getattr(self, 'n_urls', 1)
            
            if isinstance(doc, dict) and doc.get('total_images', None) is not None:
                self.logger.info(f'Document has {doc.get("total_images")} images')
                # We have images, parse them properly with the text
                # Use annotation segments to get the annotation lines
                # We have to take a top-k images
                try:
                    # Try to get embeddings from annotation segments
                    image_annot_embeddings = []
                    for i in doc['annotation_segments']:
                        # Try different possible embedding key names
                        embedding = None
                        for key in ['embedding', 'embeddings', 'image_embedding', 'annotation_embedding']:
                            if key in i:
                                embedding = i[key]
                                break
                        if embedding is not None:
                            image_annot_embeddings.append(embedding)
                    
                    if image_annot_embeddings:
                        _, top_options = vect_search(self.base_embedding, image_annot_embeddings)
                        top_options = top_options[:MAX_IMAGES_PER_DOC]
                        annotation_segments = [doc['annotation_segments'][i] for i in top_options]
                    else:
                        # If no embeddings found, just take the first few segments
                        annotation_segments = doc['annotation_segments'][:MAX_IMAGES_PER_DOC]
                    
                    annotation_image_paths = [i['image_path'].split('/')[-1] for i in annotation_segments]
                    image_numbers = [int(i.split('_')[-1].split('.')[0]) for i in annotation_image_paths]
                    
                    # Sort the annotation segments by image number
                    annotation_segments = [annotation_segments[i] for i in np.argsort(image_numbers)]
                    annotation_image_paths = [annotation_image_paths[i] for i in np.argsort(image_numbers)]
                    
                    # Search the document for line indices that contain the annotation image paths
                    annotation_lines = []
                    doc_lines = doc_text.split('\n')
                    for annotation_image_path in annotation_image_paths:
                        for l in doc_lines:
                            if annotation_image_path in l:
                                annotation_lines.append(l)
                                break
                except Exception as e:
                    self.logger.warning(f"Error processing images in document: {e}")
                    # Fall back to text-only content
                    text = f"Here are the contents of `{input_str}`:\n" + doc_text
                    return text
                
                # Get the indices of the annotation lines
                indices = get_indices(doc_text, annotation_lines)
                # Extract the chunks
                chunks = chunk_text_by_indices(doc_text, indices)
                # Start building the message content
                message_content = [{"type": "text", "text": f"Here are the contents of `{input_str}`:\n"}]
                # Check for any annotation errors
                is_annotated = [True if 'ANNOTATION ERROR' not in l else False for l in annotation_lines]
                annotation_counter = 0
                # Iterate over the chunks to build the message content
                for chunk in chunks:
                    if is_annotated[annotation_counter]: # Only add the image if the annotation is present
                        image_data = annotation_segments[annotation_counter]['image_base64']
                        image_content = get_image_content(None, image_data=image_data)
                        message_content.append(image_content)
                        # Increment the annotation counter
                        annotation_counter += 1
                    # Always add the CHUNK text, regardless of if the annotation is present
                    if len(chunk) > 0:
                        message_content.append({"type": "text", "text": chunk})
                    
                return message_content
            else:
                text = f"Here are the contents of `{input_str}`:\n" + doc_text
                return text
        except Exception as e:
            error_text = f'Error processing document: {input_str}\n{e}'
            return error_text

    def output(self):
        """Implement the abstract output method from BaseSearcher"""
        self.message_history.append({"role": "user", "content": "You have triggered the OUTPUT command. Either you have selected this yourself, or you have run out of iterations, and it is time to generate and output. You should respond with a detailed output, you no longer have to follow the format. This answer should be plain text."})
        _output = self.generator.generate(self.message_history, print_=False, response_format=None)
        return _output['text']

    def run(self, query=None, library=None):
        """Override run method to handle multi-year corpus preparation and ensure cleanup"""
        try:
            # Store library for potential multi-year processing
            self.library = library
            self.query = query
            
            # Set base attributes needed by browse method
            self.base_query = query
            self.base_embedding = self.generator._embed_text(query)
            
            # Check for multi-year and prepare combined corpus if needed
            if library:
                detected_libraries = detect_multiple_years(library)
                
                if len(detected_libraries) > 1:
                                    # Multi-year search detected
                    
                    # Create temporary combined corpus in Redis
                    self._combined_corpus = self._create_temporary_combined_corpus(detected_libraries)
                    if self._combined_corpus:
                        self._is_multi_year = True
                        # Set the current corpus for search operations
                        self.current = self._combined_corpus
                        print(f"✅ Combined corpus prepared with {len(self._combined_corpus.corpus)} documents")
                        
                        # Modify the library parameter to point to our temp corpus
                        temp_library = self._temp_corpus_name
                        return super().run(query=query, library=temp_library)
                    else:
                        print("❌ Failed to create combined corpus, falling back to single library search")
            
            # Call parent's run method to preserve all original functionality
            return super().run(query=query, library=library)
        finally:
            # Always clean up temporary corpus
            self._cleanup_temporary_corpus()

    def get_files(self, query=None, library=None):
        self.config['system_prompt'] = """You are responsible for identifying
files from a corpus of documentation that contain information
relevant to a query.

Your OUTPUT should contain a list of specific file names that contain information relevant to the query.

Here is an example of the output format:

<files>
/full/path/to/file_1
/full/path/to/file_2
/full/path/to/file_3
...
</files>
"""
        output = self.run(query=query, library=library)
        return output

if __name__ == "__main__":
    import argparse
    
    arguments = argparse.ArgumentParser(
        description='ATRP Documentation Searcher with API Key Support and Multi-Year Search',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Single year search (existing functionality)
  python documentation_searcher_with_apikey.py --library 2024_research --query "halil research" --model gemini-2.5-flash
  
  # Multi-year search using comma separation
  python documentation_searcher_with_apikey.py --library "2024_research,2021_research" --query "halil research" --model gemini-2.5-flash
  
  # Multi-year search using year range
  python documentation_searcher_with_apikey.py --library "2021-2024_research" --query "polymer synthesis" --model gemini-2.5-flash
  
  # With API key parameter (for web deployment)
  python documentation_searcher_with_apikey.py --library "2024_research,2021_research" --query "halil research" --model gemini-2.5-flash --api-key YOUR_API_KEY

Multi-Year Features:
  - Automatically detects multiple years in library parameter
  - Combines corpora temporarily in Redis for unified search
  - Automatically cleans up temporary combined corpus after search
  - Maintains all existing single-library functionality
  
Supported Multi-Year Formats:
  - Comma-separated: "2024_research,2021_research"
  - Year ranges: "2021-2024_research" (searches 2021, 2022, 2023, 2024)
  - Multiple year mentions: "2021_2024_research"

Notes:
  - If --api-key is not provided, uses GEMINI_API_KEY environment variable (current behavior)
  - If --api-key is provided, uses that key instead of environment variable
  - Backward compatible with existing scripts and workflows
  - Multi-year search combines corpora temporarily in Redis
        """
    )
    
    arguments.add_argument('--query', type=str, required=True, help='Search query')
    arguments.add_argument('--library', type=str, required=True, help='Library/corpus to search (supports multi-year: "2024_research,2021_research")')
    arguments.add_argument('--model', type=str, default=None, help='The model to use for the search')
    arguments.add_argument('--api-key', type=str, default=None, help='API key for the model (optional - uses environment variable if not provided)')
    
    args = arguments.parse_args()
    
    # Configure model
    if args.model is not None:
        docs_config['model'] = args.model
    
    # Show configuration
    detected_libs = detect_multiple_years(args.library)
    if len(detected_libs) > 1:
        print(f'🔍 Multi-year search detected: {", ".join(detected_libs)}')
        print(f'Using model: {docs_config["model"]}')
        if args.api_key:
            print('With provided API key')
        else:
            print('With environment API key')
    else:
        if args.api_key:
            print(f'Using model: {docs_config["model"]} with provided API key')
        else:
            print(f'Using model: {docs_config["model"]} with environment API key')
    
    # Create searcher with API key support
    ds = DocumentationSearcher(
        config=docs_config,
        api_key=args.api_key
    )

    # Run search
    result = ds.run(
        query=args.query,
        library=args.library
    )
    
    # Print result
    if result:
        print(result) 