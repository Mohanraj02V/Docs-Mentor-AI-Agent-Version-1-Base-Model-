import requests
from bs4 import BeautifulSoup
from trafilatura import fetch_url, extract
from urllib.parse import urlparse
import re

class ContentScraper:
    """Handles web scraping and content extraction from documentation sites"""
    
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        })
    
    def extract_main_content(self, url):
        """
        Extract main content from a URL using Trafilatura (primary) and BeautifulSoup (fallback)
        """
        try:
            # Try with Trafilatura first (better for article extraction)
            downloaded = fetch_url(url)
            content = extract(downloaded, include_comments=False, include_tables=True)
            
            if content and len(content) > 500:
                return content
                
            # Fallback to BeautifulSoup
            response = self.session.get(url, timeout=10)
            soup = BeautifulSoup(response.content, 'html.parser')
            
            # Remove unwanted elements
            for element in soup(['script', 'style', 'nav', 'footer', 'header', 'aside']):
                element.decompose()
            
            # Try to find main content container
            main_selectors = [
                'main', 
                'article',
                '[role="main"]',
                '.documentation',
                '.content',
                '#content',
                '.main-content',
                '.doc-content'
            ]
            
            main_content = None
            for selector in main_selectors:
                main_content = soup.select_one(selector)
                if main_content:
                    break
            
            if not main_content:
                # If no main content found, use body
                main_content = soup.body or soup
            
            text = main_content.get_text(separator='\n', strip=True)
            # Clean up excessive whitespace
            text = re.sub(r'\n\s*\n', '\n\n', text)
            
            return text if text and len(text) > 500 else None
            
        except Exception as e:
            print(f"Error extracting content from {url}: {e}")
            return None
    
    def is_supported_url(self, url):
        """Check if URL is from a supported documentation site"""
        supported_domains = [
            'pytorch.org', 'python.org', 'numpy.org', 'pandas.pydata.org',
            'tensorflow.org', 'scikit-learn.org', 'docs.djangoproject.com',
            'flask.palletsprojects.com', 'docs.python.org', 'matplotlib.org'
        ]
        
        domain = urlparse(url).netloc.lower()
        return any(supported_domain in domain for supported_domain in supported_domains)