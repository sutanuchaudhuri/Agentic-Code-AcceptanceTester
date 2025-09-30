"""
Code Structure Graph Module
Creates tree representation and dependency graphs for Java projects
"""

import networkx as nx
from typing import Dict, List, Set, Optional, Tuple
from dataclasses import dataclass
import re
from pathlib import Path


@dataclass
class JavaClass:
    """Represents a Java class with its metadata"""
    name: str
    package: str
    file_path: str
    imports: List[str]
    extends: Optional[str] = None
    implements: List[str] = None
    annotations: List[str] = None
    methods: List[str] = None
    fields: List[str] = None


class CodeStructureGraph:
    """Builds and manages code structure and dependency graphs"""
    
    def __init__(self):
        self.dependency_graph = nx.DiGraph()
        self.package_tree = {}
        self.classes: Dict[str, JavaClass] = {}
        
    def parse_java_class(self, file_path: str, content: str) -> JavaClass:
        """
        Parse a Java file and extract class information
        
        Args:
            file_path: Path to the Java file
            content: Content of the Java file
            
        Returns:
            JavaClass object with parsed information
        """
        # Extract package
        package_match = re.search(r'package\s+([\w\.]+)\s*;', content)
        package = package_match.group(1) if package_match else ""
        
        # Extract class name
        class_match = re.search(r'(?:public\s+)?(?:abstract\s+)?(?:final\s+)?class\s+(\w+)', content)
        if not class_match:
            class_match = re.search(r'(?:public\s+)?interface\s+(\w+)', content)
        class_name = class_match.group(1) if class_match else Path(file_path).stem
        
        # Extract imports
        import_pattern = r'import\s+(?:static\s+)?([\w\.\*]+)\s*;'
        imports = re.findall(import_pattern, content)
        
        # Extract extends
        extends_match = re.search(r'class\s+\w+\s+extends\s+(\w+)', content)
        extends = extends_match.group(1) if extends_match else None
        
        # Extract implements
        implements_pattern = r'(?:class\s+\w+(?:\s+extends\s+\w+)?\s+implements\s+|interface\s+\w+\s+extends\s+)([\w\s,]+)'
        implements_match = re.search(implements_pattern, content)
        implements = []
        if implements_match:
            implements = [iface.strip() for iface in implements_match.group(1).split(',')]
        
        # Extract annotations
        annotation_pattern = r'@(\w+)(?:\([^)]*\))?'
        annotations = re.findall(annotation_pattern, content)
        
        # Extract method names
        method_pattern = r'(?:public|private|protected)\s+(?:static\s+)?(?:\w+\s+)*(\w+)\s*\([^)]*\)\s*{'
        methods = re.findall(method_pattern, content)
        
        # Extract field names
        field_pattern = r'(?:public|private|protected)\s+(?:static\s+)?(?:final\s+)?[\w<>\[\]]+\s+(\w+)\s*[=;]'
        fields = re.findall(field_pattern, content)
        
        return JavaClass(
            name=class_name,
            package=package,
            file_path=file_path,
            imports=imports,
            extends=extends,
            implements=implements,
            annotations=annotations,
            methods=methods,
            fields=fields
        )
    
    def build_package_tree(self, classes: List[JavaClass]) -> Dict:
        """
        Build a hierarchical tree of packages and classes
        
        Args:
            classes: List of JavaClass objects
            
        Returns:
            Nested dictionary representing package hierarchy
        """
        tree = {}
        
        for java_class in classes:
            if java_class.package:
                parts = java_class.package.split('.')
                current = tree
                
                # Navigate/create package hierarchy
                for part in parts:
                    if part not in current:
                        current[part] = {'_classes': []}
                    current = current[part]
                
                # Add class to the leaf package
                if '_classes' not in current:
                    current['_classes'] = []
                current['_classes'].append(java_class.name)
            else:
                # Classes without package go to root
                if '_classes' not in tree:
                    tree['_classes'] = []
                tree['_classes'].append(java_class.name)
        
        self.package_tree = tree
        return tree
    
    def build_dependency_graph(self, classes: List[JavaClass]) -> nx.DiGraph:
        """
        Build a directed graph showing dependencies between classes
        
        Args:
            classes: List of JavaClass objects
            
        Returns:
            NetworkX directed graph
        """
        # Create a mapping of class names to full package.class names
        class_mapping = {}
        for java_class in classes:
            full_name = f"{java_class.package}.{java_class.name}" if java_class.package else java_class.name
            class_mapping[java_class.name] = full_name
            self.classes[full_name] = java_class
        
        # Add all classes as nodes
        for java_class in classes:
            full_name = f"{java_class.package}.{java_class.name}" if java_class.package else java_class.name
            self.dependency_graph.add_node(full_name, **{
                'class_name': java_class.name,
                'package': java_class.package,
                'file_path': java_class.file_path,
                'annotations': java_class.annotations
            })
        
        # Add edges based on dependencies
        for java_class in classes:
            source_full_name = f"{java_class.package}.{java_class.name}" if java_class.package else java_class.name
            
            # Add dependencies from imports
            for import_stmt in java_class.imports:
                # Check if this import refers to another class in our project
                for target_class in classes:
                    target_full_name = f"{target_class.package}.{target_class.name}" if target_class.package else target_class.name
                    
                    # Match direct import or wildcard import
                    if (import_stmt == target_full_name or 
                        (import_stmt.endswith('*') and target_full_name.startswith(import_stmt[:-1]))):
                        self.dependency_graph.add_edge(source_full_name, target_full_name, 
                                                     relationship='imports')
            
            # Add inheritance dependencies
            if java_class.extends:
                for target_class in classes:
                    if target_class.name == java_class.extends:
                        target_full_name = f"{target_class.package}.{target_class.name}" if target_class.package else target_class.name
                        self.dependency_graph.add_edge(source_full_name, target_full_name,
                                                     relationship='extends')
            
            # Add interface implementation dependencies
            if java_class.implements:
                for interface in java_class.implements:
                    for target_class in classes:
                        if target_class.name == interface:
                            target_full_name = f"{target_class.package}.{target_class.name}" if target_class.package else target_class.name
                            self.dependency_graph.add_edge(source_full_name, target_full_name,
                                                         relationship='implements')
        
        return self.dependency_graph
    
    def get_dependencies(self, class_name: str) -> List[str]:
        """
        Get all dependencies for a given class
        
        Args:
            class_name: Full class name (package.class)
            
        Returns:
            List of dependent class names
        """
        if class_name in self.dependency_graph:
            return list(self.dependency_graph.successors(class_name))
        return []
    
    def get_dependents(self, class_name: str) -> List[str]:
        """
        Get all classes that depend on the given class
        
        Args:
            class_name: Full class name (package.class)
            
        Returns:
            List of dependent class names
        """
        if class_name in self.dependency_graph:
            return list(self.dependency_graph.predecessors(class_name))
        return []
    
    def find_dependency_chain(self, start_class: str, end_class: str) -> List[str]:
        """
        Find dependency chain between two classes
        
        Args:
            start_class: Starting class name
            end_class: Target class name
            
        Returns:
            List of classes in the dependency path
        """
        try:
            return nx.shortest_path(self.dependency_graph, start_class, end_class)
        except nx.NetworkXNoPath:
            return []
    
    def get_strongly_connected_components(self) -> List[List[str]]:
        """
        Find circular dependencies (strongly connected components)
        
        Returns:
            List of lists, each containing classes in a circular dependency
        """
        return [list(component) for component in nx.strongly_connected_components(self.dependency_graph)]
    
    def export_graph_visualization(self, output_path: str = "dependency_graph.dot"):
        """
        Export the dependency graph in DOT format for visualization
        
        Args:
            output_path: Path to save the DOT file
        """
        nx.drawing.nx_pydot.write_dot(self.dependency_graph, output_path)
    
    def print_package_tree(self, tree: Dict = None, indent: int = 0):
        """
        Print the package tree in a readable format
        
        Args:
            tree: Package tree dictionary (uses self.package_tree if None)
            indent: Current indentation level
        """
        if tree is None:
            tree = self.package_tree
            
        for key, value in tree.items():
            if key == '_classes':
                for class_name in value:
                    print("  " * indent + f"📄 {class_name}")
            else:
                print("  " * indent + f"📁 {key}/")
                if isinstance(value, dict):
                    self.print_package_tree(value, indent + 1)


if __name__ == "__main__":
    # Example usage
    graph = CodeStructureGraph()
    
    # Example Java content
    example_content = """
    package com.example.service;
    
    import com.example.model.User;
    import org.springframework.stereotype.Service;
    
    @Service
    public class UserService {
        public User findUser(String id) {
            return new User();
        }
    }
    """
    
    java_class = graph.parse_java_class("UserService.java", example_content)
    print(f"Parsed class: {java_class.name} in package: {java_class.package}")