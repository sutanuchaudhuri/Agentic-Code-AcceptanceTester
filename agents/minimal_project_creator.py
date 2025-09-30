"""
Minimal Project Creator Module
Creates a compilable subset of a Spring project containing only endpoints and their dependencies
"""

import os
import shutil
from pathlib import Path
from typing import List, Dict, Set, Optional
import re
from dataclasses import dataclass

from endpoint_extractor import SpringEndpoint
from code_structure_graph import CodeStructureGraph, JavaClass


@dataclass
class ProjectFile:
    """Represents a file to include in the minimal project"""
    source_path: str
    relative_path: str
    content: str
    file_type: str  # 'java', 'config', 'build', 'resource'


class MinimalProjectCreator:
    """Creates a minimal compilable subset of a Spring project"""
    
    def __init__(self):
        self.essential_files = {
            # Build files
            'pom.xml', 'build.gradle', 'gradle.properties', 'gradlew', 'gradlew.bat',
            'mvnw', 'mvnw.cmd', '.mvn/wrapper/maven-wrapper.properties',
            
            # Configuration files
            'application.properties', 'application.yml', 'application.yaml',
            'bootstrap.properties', 'bootstrap.yml', 'bootstrap.yaml',
            
            # Spring configuration
            'META-INF/spring.factories', 'META-INF/additional-spring-configuration-metadata.json'
        }
        
        self.essential_annotations = {
            'SpringBootApplication', 'Configuration', 'EnableAutoConfiguration',
            'ComponentScan', 'EnableWebSecurity', 'EnableJpaRepositories'
        }
    
    def create_minimal_project(self, project_path: str, endpoints: List[SpringEndpoint], 
                             dependency_graph: CodeStructureGraph, 
                             java_files_content: Dict[str, str],
                             output_path: str) -> Dict:
        """
        Create a minimal project containing only endpoints and their dependencies
        
        Args:
            project_path: Path to the original project
            endpoints: List of extracted endpoints
            dependency_graph: Code dependency graph
            java_files_content: Dictionary of file contents
            output_path: Path where to create the minimal project
            
        Returns:
            Dictionary containing creation results
        """
        project_root = Path(project_path)
        output_root = Path(output_path)
        
        # Clean output directory
        if output_root.exists():
            shutil.rmtree(output_root)
        output_root.mkdir(parents=True, exist_ok=True)
        
        # Collect required files
        required_files = self._collect_required_files(
            project_root, endpoints, dependency_graph, java_files_content
        )
        
        # Copy files to output directory
        copied_files = self._copy_files_to_output(project_root, output_root, required_files)
        
        # Generate main application class if not present
        main_class_created = self._ensure_main_application_class(
            output_root, required_files, java_files_content
        )
        
        # Create minimal configuration
        config_created = self._create_minimal_configuration(output_root, endpoints)
        
        # Update build files to include only necessary dependencies
        build_updated = self._update_build_files(output_root, endpoints)
        
        return {
            'success': True,
            'output_path': str(output_root),
            'files_copied': len(copied_files),
            'java_files': len([f for f in copied_files if f.endswith('.java')]),
            'main_class_created': main_class_created,
            'config_created': config_created,
            'build_updated': build_updated,
            'endpoint_count': len(endpoints),
            'file_list': copied_files
        }
    
    def _collect_required_files(self, project_root: Path, endpoints: List[SpringEndpoint], 
                               dependency_graph: CodeStructureGraph, 
                               java_files_content: Dict[str, str]) -> Set[str]:
        """Collect all files required for the minimal project"""
        required_files = set()
        
        # Add endpoint classes
        for endpoint in endpoints:
            required_files.add(endpoint.file_path)
        
        # Add their dependencies
        required_files.update(self._find_dependencies(endpoints, dependency_graph, java_files_content))
        
        # Add essential configuration and build files
        required_files.update(self._find_essential_files(project_root))
        
        # Add model classes used by endpoints
        required_files.update(self._find_model_classes(endpoints, java_files_content))
        
        return required_files
    
    def _find_dependencies(self, endpoints: List[SpringEndpoint], 
                          dependency_graph: CodeStructureGraph,
                          java_files_content: Dict[str, str]) -> Set[str]:
        """Find all Java classes that endpoints depend on"""
        dependencies = set()
        visited = set()
        
        # Get all endpoint classes
        endpoint_classes = set()
        for endpoint in endpoints:
            # Find the full class name for this endpoint
            for file_path, content in java_files_content.items():
                if file_path == endpoint.file_path:
                    package_match = re.search(r'package\s+([\w\.]+)\s*;', content)
                    package = package_match.group(1) if package_match else ""
                    full_class_name = f"{package}.{endpoint.class_name}" if package else endpoint.class_name
                    endpoint_classes.add(full_class_name)
                    break
        
        # Recursively find dependencies
        for class_name in endpoint_classes:
            self._find_dependencies_recursive(class_name, dependency_graph, dependencies, visited)
        
        # Convert full class names back to file paths
        file_dependencies = set()
        for class_name in dependencies:
            if class_name in dependency_graph.classes:
                java_class = dependency_graph.classes[class_name]
                file_dependencies.add(java_class.file_path)
        
        return file_dependencies
    
    def _find_dependencies_recursive(self, class_name: str, dependency_graph: CodeStructureGraph,
                                   dependencies: Set[str], visited: Set[str]):
        """Recursively find all dependencies of a class"""
        if class_name in visited:
            return
        
        visited.add(class_name)
        dependencies.add(class_name)
        
        # Get direct dependencies
        direct_deps = dependency_graph.get_dependencies(class_name)
        for dep in direct_deps:
            self._find_dependencies_recursive(dep, dependency_graph, dependencies, visited)
    
    def _find_essential_files(self, project_root: Path) -> Set[str]:
        """Find essential configuration and build files"""
        essential_files = set()
        
        for file_pattern in self.essential_files:
            # Handle both direct files and patterns
            if '*' in file_pattern:
                # Use glob for patterns
                for file_path in project_root.rglob(file_pattern):
                    if file_path.is_file():
                        relative_path = file_path.relative_to(project_root)
                        essential_files.add(str(relative_path))
            else:
                file_path = project_root / file_pattern
                if file_path.exists():
                    essential_files.add(file_pattern)
                
                # Also check in src/main/resources
                resources_path = project_root / "src" / "main" / "resources" / file_pattern
                if resources_path.exists():
                    relative_path = resources_path.relative_to(project_root)
                    essential_files.add(str(relative_path))
        
        return essential_files
    
    def _find_model_classes(self, endpoints: List[SpringEndpoint], 
                           java_files_content: Dict[str, str]) -> Set[str]:
        """Find model classes used as parameters or return types in endpoints"""
        model_classes = set()
        
        # Collect all types used in endpoints
        used_types = set()
        for endpoint in endpoints:
            # Add return type
            if endpoint.return_type and not self._is_primitive_type(endpoint.return_type):
                used_types.add(self._extract_base_type(endpoint.return_type))
            
            # Add parameter types
            for param in endpoint.parameters:
                if not self._is_primitive_type(param.type):
                    used_types.add(self._extract_base_type(param.type))
        
        # Find corresponding Java files
        for file_path, content in java_files_content.items():
            class_name_match = re.search(r'(?:public\s+)?class\s+(\w+)', content)
            if class_name_match:
                class_name = class_name_match.group(1)
                if class_name in used_types:
                    model_classes.add(file_path)
        
        return model_classes
    
    def _is_primitive_type(self, type_name: str) -> bool:
        """Check if a type is a primitive or standard Java type"""
        primitive_types = {
            'void', 'boolean', 'byte', 'char', 'short', 'int', 'long', 'float', 'double',
            'String', 'Boolean', 'Byte', 'Character', 'Short', 'Integer', 'Long', 
            'Float', 'Double', 'Object', 'List', 'Set', 'Map', 'Collection',
            'ResponseEntity', 'HttpServletRequest', 'HttpServletResponse'
        }
        
        base_type = self._extract_base_type(type_name)
        return base_type in primitive_types or base_type.startswith('java.')
    
    def _extract_base_type(self, type_name: str) -> str:
        """Extract base type from generic types like List<User> -> List"""
        # Remove generics
        base_type = re.sub(r'<[^>]*>', '', type_name)
        # Remove array brackets
        base_type = re.sub(r'\[\]', '', base_type)
        return base_type.strip()
    
    def _copy_files_to_output(self, project_root: Path, output_root: Path, 
                             required_files: Set[str]) -> List[str]:
        """Copy required files to output directory"""
        copied_files = []
        
        for relative_path in required_files:
            source_file = project_root / relative_path
            target_file = output_root / relative_path
            
            if source_file.exists() and source_file.is_file():
                # Create parent directories
                target_file.parent.mkdir(parents=True, exist_ok=True)
                
                # Copy file
                shutil.copy2(source_file, target_file)
                copied_files.append(relative_path)
        
        return copied_files
    
    def _ensure_main_application_class(self, output_root: Path, required_files: Set[str],
                                     java_files_content: Dict[str, str]) -> bool:
        """Ensure there's a main application class with @SpringBootApplication"""
        
        # Check if we already have a main class
        for file_path in required_files:
            if file_path in java_files_content:
                content = java_files_content[file_path]
                if '@SpringBootApplication' in content and 'main(' in content:
                    return False  # Already have main class
        
        # Create minimal main application class
        main_class_content = '''package com.example;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class Application {
    public static void main(String[] args) {
        SpringApplication.run(Application.class, args);
    }
}
'''
        
        # Create directory structure
        main_dir = output_root / "src" / "main" / "java" / "com" / "example"
        main_dir.mkdir(parents=True, exist_ok=True)
        
        # Write main class
        main_file = main_dir / "Application.java"
        with open(main_file, 'w', encoding='utf-8') as f:
            f.write(main_class_content)
        
        return True
    
    def _create_minimal_configuration(self, output_root: Path, endpoints: List[SpringEndpoint]) -> bool:
        """Create minimal application.properties if not present"""
        
        config_file = output_root / "src" / "main" / "resources" / "application.properties"
        
        if config_file.exists():
            return False  # Configuration already exists
        
        # Create resources directory
        config_file.parent.mkdir(parents=True, exist_ok=True)
        
        # Create minimal configuration
        config_content = '''# Minimal Spring Boot Configuration
server.port=8080
spring.application.name=minimal-spring-app

# Disable unnecessary auto-configurations
spring.autoconfigure.exclude=\\
  org.springframework.boot.autoconfigure.orm.jpa.HibernateJpaAutoConfiguration,\\
  org.springframework.boot.autoconfigure.jdbc.DataSourceAutoConfiguration

# Logging configuration
logging.level.root=INFO
logging.level.com.example=DEBUG
'''
        
        with open(config_file, 'w', encoding='utf-8') as f:
            f.write(config_content)
        
        return True
    
    def _update_build_files(self, output_root: Path, endpoints: List[SpringEndpoint]) -> bool:
        """Update build files to include only necessary dependencies"""
        
        # Check for Maven pom.xml
        pom_file = output_root / "pom.xml"
        if pom_file.exists():
            return self._update_maven_dependencies(pom_file, endpoints)
        
        # Check for Gradle build.gradle
        gradle_file = output_root / "build.gradle"
        if gradle_file.exists():
            return self._update_gradle_dependencies(gradle_file, endpoints)
        
        return False
    
    def _update_maven_dependencies(self, pom_file: Path, endpoints: List[SpringEndpoint]) -> bool:
        """Update Maven pom.xml with minimal dependencies"""
        
        try:
            with open(pom_file, 'r', encoding='utf-8') as f:
                content = f.read()
            
            # Basic Spring Boot dependencies needed for web endpoints
            minimal_deps = '''
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-web</artifactId>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-test</artifactId>
            <scope>test</scope>
        </dependency>'''
            
            # Add JSON dependency if endpoints use @RequestBody
            if any(any(param.annotation == 'RequestBody' for param in endpoint.parameters) 
                   for endpoint in endpoints):
                minimal_deps += '''
        <dependency>
            <groupId>com.fasterxml.jackson.core</groupId>
            <artifactId>jackson-databind</artifactId>
        </dependency>'''
            
            # Replace dependencies section
            deps_pattern = r'<dependencies>.*?</dependencies>'
            new_deps = f'<dependencies>{minimal_deps}\n    </dependencies>'
            
            if re.search(deps_pattern, content, re.DOTALL):
                updated_content = re.sub(deps_pattern, new_deps, content, flags=re.DOTALL)
            else:
                # Add dependencies section before </project>
                updated_content = content.replace('</project>', f'    {new_deps}\n</project>')
            
            with open(pom_file, 'w', encoding='utf-8') as f:
                f.write(updated_content)
            
            return True
            
        except Exception as e:
            print(f"Error updating pom.xml: {e}")
            return False
    
    def _update_gradle_dependencies(self, gradle_file: Path, endpoints: List[SpringEndpoint]) -> bool:
        """Update Gradle build.gradle with minimal dependencies"""
        
        try:
            with open(gradle_file, 'r', encoding='utf-8') as f:
                content = f.read()
            
            # Basic dependencies
            minimal_deps = '''dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
'''
            
            # Add JSON dependency if needed
            if any(any(param.annotation == 'RequestBody' for param in endpoint.parameters) 
                   for endpoint in endpoints):
                minimal_deps += "    implementation 'com.fasterxml.jackson.core:jackson-databind'\n"
            
            minimal_deps += "}"
            
            # Replace dependencies block
            deps_pattern = r'dependencies\s*\{[^}]*\}'
            
            if re.search(deps_pattern, content, re.DOTALL):
                updated_content = re.sub(deps_pattern, minimal_deps, content, flags=re.DOTALL)
            else:
                # Append dependencies
                updated_content = content + f'\n\n{minimal_deps}'
            
            with open(gradle_file, 'w', encoding='utf-8') as f:
                f.write(updated_content)
            
            return True
            
        except Exception as e:
            print(f"Error updating build.gradle: {e}")
            return False


if __name__ == "__main__":
    # Example usage
    creator = MinimalProjectCreator()
    print("Minimal Project Creator initialized")
    print("Use create_minimal_project() method to create a subset project")