from langchain.text_splitter import RecursiveCharacterTextSplitter
import re

class ContentChunker:
    """Handles splitting content into manageable chunks for AI processing"""
    
    def __init__(self, chunk_size=1000, chunk_overlap=200):
        self.splitter = RecursiveCharacterTextSplitter(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            length_function=len,
            separators=["\n\n", "\n", " ", ""]
        )
    
    def chunk_content(self, content):
        """Split content into chunks while preserving structure"""
        if not content:
            return []
        
        # First, try to split by headings to maintain context
        heading_pattern = r'(^#+ .+$|^[A-Z][A-Za-z ]{5,}$)'
        sections = re.split(heading_pattern, content, flags=re.MULTILINE)
        
        chunks = []
        current_section = ""
        
        for i, section in enumerate(sections):
            if re.match(heading_pattern, section) and i > 0:
                # Save previous section and start new one
                if current_section:
                    section_chunks = self.splitter.split_text(current_section)
                    chunks.extend(section_chunks)
                current_section = section + "\n"
            else:
                current_section += section + "\n"
        
        # Add the last section
        if current_section:
            section_chunks = self.splitter.split_text(current_section)
            chunks.extend(section_chunks)
        
        return chunks
    
    def chunk_by_headings(self, content, max_chunk_size=1500):
        """Alternative method that respects heading structure"""
        if not content:
            return []
            
        # Split by major headings
        lines = content.split('\n')
        chunks = []
        current_chunk = []
        current_size = 0
        
        for line in lines:
            line_size = len(line)
            
            # Check if this line is a heading
            is_heading = line.startswith('#') or (len(line) > 0 and line.isupper() and len(line) < 100)
            
            if is_heading and current_size > 0:
                # Save current chunk and start new one
                chunks.append('\n'.join(current_chunk))
                current_chunk = [line]
                current_size = line_size
            elif current_size + line_size > max_chunk_size and current_size > 0:
                # Chunk is full, save it
                chunks.append('\n'.join(current_chunk))
                current_chunk = [line]
                current_size = line_size
            else:
                current_chunk.append(line)
                current_size += line_size + 1  # +1 for newline
        
        # Add the last chunk
        if current_chunk:
            chunks.append('\n'.join(current_chunk))
        
        return chunks