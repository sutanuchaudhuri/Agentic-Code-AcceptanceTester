"""
Java File Extractor Module
Recursively finds and extracts all Java files from a project directory
"""

import os
from pathlib import Path
from typing import List, Dict, Optional
import re


class JavaFileExtractor:
    """Extracts and processes Java files from a project directory"""
    
    def __init__(self, project_path: str):
        self.project_path = Path(project_path)
        self.java_files: List[Path] = []
        self.file_contents: Dict[str, str] = {}
        
    def extract_java_files(self) -> List[Path]:
        """
        Recursively find all Java files in the project directory
        
        Returns:
            List of Path objects pointing to Java files
        """
        java_files = []
        
        if not self.project_path.exists():
            raise FileNotFoundError(f"Project path does not exist: {self.project_path}")
            
        # Walk through all directories and subdirectories
        for root, dirs, files in os.walk(self.project_path):
            # Skip common non-source directories
            dirs[:] = [d for d in dirs if d not in {'.git', '.gradle', '.idea', 'target', 'build', 'node_modules'}]
            
            for file in files:
                if file.endswith('.java'):
                    java_file_path = Path(root) / file
                    java_files.append(java_file_path)
                    
        self.java_files = java_files
        return java_files
    
    def create_file_content_mapping(self) -> Dict[str, str]:
        """
        Create a dictionary mapping file names to their contents
        
        Returns:
            Dictionary with file paths as keys and file contents as values
        """
        file_contents = {}
        
        for java_file in self.java_files:
            try:
                with open(java_file, 'r', encoding='utf-8') as f:
                    content = f.read()
                    # Use relative path from project root as key
                    relative_path = java_file.relative_to(self.project_path)
                    file_contents[str(relative_path)] = content
            except Exception as e:
                print(f"Error reading file {java_file}: {e}")
                
        self.file_contents = file_contents
        return file_contents
    
    def extract_package_name(self, content: str) -> Optional[str]:
        """
        Extract package name from Java file content
        
        Args:
            content: Java file content
            
        Returns:
            Package name or None if not found
        """
        package_match = re.search(r'package\s+([\w\.]+)\s*;', content)
        return package_match.group(1) if package_match else None
    
    def extract_class_name(self, content: str) -> Optional[str]:
        """
        Extract main class name from Java file content
        
        Args:
            content: Java file content
            
        Returns:
            Class name or None if not found
        """
        # Look for public class first, then any class
        class_match = re.search(r'public\s+class\s+(\w+)', content)
        if not class_match:
            class_match = re.search(r'class\s+(\w+)', content)
        return class_match.group(1) if class_match else None
    
    def extract_imports(self, content: str) -> List[str]:
        """
        Extract all import statements from Java file content
        
        Args:
            content: Java file content
            
        Returns:
            List of import statements
        """
        import_pattern = r'import\s+(static\s+)?([\w\.\*]+)\s*;'
        matches = re.findall(import_pattern, content)
        return [match[1] for match in matches]
    
    def get_file_info(self, file_path: str) -> Dict:
        """
        Get comprehensive information about a Java file
        
        Args:
            file_path: Relative path to the Java file
            
        Returns:
            Dictionary containing file information
        """
        if file_path not in self.file_contents:
            return {}
            
        content = self.file_contents[file_path]
        
        return {
            'path': file_path,
            'package': self.extract_package_name(content),
            'class_name': self.extract_class_name(content),
            'imports': self.extract_imports(content),
            'content': content,
            'size': len(content)
        }
    
    def get_all_files_info(self) -> List[Dict]:
        """
        Get information for all Java files
        
        Returns:
            List of dictionaries containing file information
        """
        return [self.get_file_info(file_path) for file_path in self.file_contents.keys()]


if __name__ == "__main__":
    # Example usage
    extractor = JavaFileExtractor("/path/to/java/project")
    java_files = extractor.extract_java_files()
    file_contents = extractor.create_file_content_mapping()
    
    print(f"Found {len(java_files)} Java files")
    for file_info in extractor.get_all_files_info():
        print(f"File: {file_info['path']}, Package: {file_info['package']}, Class: {file_info['class_name']}")