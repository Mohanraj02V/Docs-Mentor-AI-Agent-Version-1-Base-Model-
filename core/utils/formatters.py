import markdown
from bs4 import BeautifulSoup
import re

class ContentFormatter:
    """Handles formatting and presentation of processed content"""
    
    def __init__(self):
        pass
    
    def markdown_to_html(self, markdown_text):
        """Convert markdown text to HTML"""
        if not markdown_text:
            return ""
        
        # Convert markdown to HTML
        html = markdown.markdown(markdown_text, extensions=['fenced_code', 'tables'])
        
        # Clean up HTML
        soup = BeautifulSoup(html, 'html.parser')
        
        # Add CSS classes for styling
        for h3 in soup.find_all('h3'):
            if 'Simplified Explanation' in h3.text:
                h3['class'] = 'explanation-header'
            elif 'Real-World Analogy' in h3.text:
                h3['class'] = 'analogy-header'
            elif 'Code Example' in h3.text:
                h3['class'] = 'code-header'
        
        for code_block in soup.find_all('code'):
            if not code_block.find_parent('pre'):
                code_block['class'] = 'inline-code'
        
        return str(soup)
    
    def combine_chunks(self, chunk_results):
        """Combine processed chunks into a cohesive document"""
        if not chunk_results:
            return ""
        
        combined = []
        
        for i, result in enumerate(chunk_results):
            if result and result.strip():
                # Add a separator between chunks
                if i > 0:
                    combined.append("\n\n---\n\n")
                combined.append(result)
        
        return "\n".join(combined)
    
    def create_download_content(self, html_content, original_url):
        """Create content for download (Markdown format)"""
        # Create a simple header with the original URL
        header = f"# Documentation Simplified\n\n*Generated from: {original_url}*\n\n---\n\n"
        
        # Convert HTML back to Markdown (simplified approach)
        # This is a basic conversion - for production you might want a proper HTML-to-Markdown library
        markdown_content = html_content
        markdown_content = re.sub(r'<h3[^>]*>(.*?)</h3>', r'### \1', markdown_content)
        markdown_content = re.sub(r'<p>(.*?)</p>', r'\1\n', markdown_content)
        markdown_content = re.sub(r'<pre><code>(.*?)</code></pre>', r'```python\n\1\n```', markdown_content, flags=re.DOTALL)
        markdown_content = re.sub(r'<code class="inline-code">(.*?)</code>', r'`\1`', markdown_content)
        markdown_content = re.sub(r'<.*?>', '', markdown_content)  # Remove all other HTML tags
        
        return header + markdown_content