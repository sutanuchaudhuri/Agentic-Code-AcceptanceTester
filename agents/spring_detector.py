"""
Spring Project Detector Module
Identifies Spring projects and extracts Spring-specific information
"""

import re
from typing import List, Dict, Set, Optional, Tuple
from pathlib import Path
import xml.etree.ElementTree as ET


class SpringProjectDetector:
    """Detects and analyzes Spring Boot/Spring projects"""
    
    def __init__(self):
        self.spring_annotations = {
            # Core Spring annotations
            'Component', 'Service', 'Repository', 'Controller', 'RestController',
            'Configuration', 'Bean', 'Autowired', 'Qualifier', 'Value',
            
            # Spring Boot annotations
            'SpringBootApplication', 'EnableAutoConfiguration', 'ComponentScan',
            'ConfigurationProperties', 'ConditionalOnProperty', 'ConditionalOnClass',
            
            # Web annotations
            'RequestMapping', 'GetMapping', 'PostMapping', 'PutMapping', 'DeleteMapping',
            'PatchMapping', 'RequestParam', 'PathVariable', 'RequestBody', 'ResponseBody',
            
            # Data annotations
            'Entity', 'Table', 'Id', 'GeneratedValue', 'Column', 'JoinColumn',
            'OneToMany', 'ManyToOne', 'ManyToMany', 'OneToOne',
            
            # Security annotations
            'EnableWebSecurity', 'PreAuthorize', 'PostAuthorize', 'Secured',
            
            # Transaction annotations
            'Transactional', 'EnableTransactionManagement'
        }
        
        self.spring_imports = {
            'org.springframework', 'org.springframework.boot', 'org.springframework.web',
            'org.springframework.data', 'org.springframework.security',
            'org.springframework.transaction', 'org.springframework.context'
        }
    
    def is_spring_project(self, project_path: str, java_files_content: Dict[str, str]) -> bool:
        """
        Determine if the project is a Spring project
        
        Args:
            project_path: Path to the project root
            java_files_content: Dictionary of file paths to contents
            
        Returns:
            True if Spring project detected, False otherwise
        """
        project_root = Path(project_path)
        
        # Check for Spring Boot indicators
        spring_indicators = 0
        
        # 1. Check for pom.xml or build.gradle with Spring dependencies
        if self._check_build_files(project_root):
            spring_indicators += 2
        
        # 2. Check for application.properties/yml
        if self._check_config_files(project_root):
            spring_indicators += 1
        
        # 3. Check for Spring annotations in Java files
        spring_annotations_found = self._check_spring_annotations(java_files_content)
        if spring_annotations_found > 0:
            spring_indicators += min(spring_annotations_found, 3)  # Cap at 3 points
        
        # 4. Check for Spring imports in Java files
        spring_imports_found = self._check_spring_imports(java_files_content)
        if spring_imports_found > 0:
            spring_indicators += min(spring_imports_found, 2)  # Cap at 2 points
        
        # Consider it a Spring project if we have at least 2 indicators
        return spring_indicators >= 2
    
    def _check_build_files(self, project_root: Path) -> bool:
        """Check for Spring dependencies in build files"""
        # Check pom.xml
        pom_file = project_root / "pom.xml"
        if pom_file.exists():
            try:
                with open(pom_file, 'r', encoding='utf-8') as f:
                    content = f.read()
                    if any(keyword in content for keyword in 
                           ['spring-boot', 'spring-web', 'spring-core', 'springframework']):
                        return True
            except Exception:
                pass
        
        # Check build.gradle
        gradle_file = project_root / "build.gradle"
        if gradle_file.exists():
            try:
                with open(gradle_file, 'r', encoding='utf-8') as f:
                    content = f.read()
                    if any(keyword in content for keyword in 
                           ['spring-boot', 'spring-web', 'springframework']):
                        return True
            except Exception:
                pass
        
        return False
    
    def _check_config_files(self, project_root: Path) -> bool:
        """Check for Spring configuration files"""
        config_files = [
            "application.properties", "application.yml", "application.yaml",
            "bootstrap.properties", "bootstrap.yml", "bootstrap.yaml"
        ]
        
        # Check in src/main/resources
        resources_dir = project_root / "src" / "main" / "resources"
        if resources_dir.exists():
            for config_file in config_files:
                if (resources_dir / config_file).exists():
                    return True
        
        # Check in project root
        for config_file in config_files:
            if (project_root / config_file).exists():
                return True
        
        return False
    
    def _check_spring_annotations(self, java_files_content: Dict[str, str]) -> int:
        """Count Spring annotations in Java files"""
        annotations_found = 0
        
        for content in java_files_content.values():
            for annotation in self.spring_annotations:
                if f"@{annotation}" in content:
                    annotations_found += 1
        
        return annotations_found
    
    def _check_spring_imports(self, java_files_content: Dict[str, str]) -> int:
        """Count Spring imports in Java files"""
        imports_found = 0
        
        for content in java_files_content.values():
            import_pattern = r'import\s+([\w\.]+)\s*;'
            imports = re.findall(import_pattern, content)
            
            for import_stmt in imports:
                if any(spring_import in import_stmt for spring_import in self.spring_imports):
                    imports_found += 1
        
        return imports_found
    
    def extract_spring_configurations(self, java_files_content: Dict[str, str]) -> Dict[str, List[str]]:
        """
        Extract Spring configuration classes and their beans
        
        Args:
            java_files_content: Dictionary of file paths to contents
            
        Returns:
            Dictionary mapping configuration files to their bean methods
        """
        configurations = {}
        
        for file_path, content in java_files_content.items():
            if '@Configuration' in content:
                # Extract bean methods
                bean_pattern = r'@Bean[^}]*?\s+(?:public\s+)?[\w<>\[\]]+\s+(\w+)\s*\([^)]*\)'
                beans = re.findall(bean_pattern, content, re.DOTALL)
                configurations[file_path] = beans
        
        return configurations
    
    def extract_component_scan_packages(self, java_files_content: Dict[str, str]) -> List[str]:
        """
        Extract packages configured for component scanning
        
        Args:
            java_files_content: Dictionary of file paths to contents
            
        Returns:
            List of packages to scan
        """
        scan_packages = set()
        
        for content in java_files_content.values():
            # Look for @ComponentScan annotation
            component_scan_pattern = r'@ComponentScan\s*\([^)]*basePackages\s*=\s*[{"]([^}"]+)["}][^)]*\)'
            matches = re.findall(component_scan_pattern, content)
            
            for match in matches:
                # Handle array of packages
                packages = [pkg.strip().strip('"') for pkg in match.split(',')]
                scan_packages.update(packages)
            
            # Also check for @SpringBootApplication which implies component scanning
            if '@SpringBootApplication' in content:
                # Extract package from the file
                package_match = re.search(r'package\s+([\w\.]+)\s*;', content)
                if package_match:
                    scan_packages.add(package_match.group(1))
        
        return list(scan_packages)
    
    def get_spring_project_info(self, project_path: str, java_files_content: Dict[str, str]) -> Dict:
        """
        Get comprehensive Spring project information
        
        Args:
            project_path: Path to the project root
            java_files_content: Dictionary of file paths to contents
            
        Returns:
            Dictionary containing Spring project analysis
        """
        if not self.is_spring_project(project_path, java_files_content):
            return {'is_spring_project': False}
        
        return {
            'is_spring_project': True,
            'configurations': self.extract_spring_configurations(java_files_content),
            'component_scan_packages': self.extract_component_scan_packages(java_files_content),
            'spring_annotations_count': self._check_spring_annotations(java_files_content),
            'spring_imports_count': self._check_spring_imports(java_files_content),
            'has_build_config': self._check_build_files(Path(project_path)),
            'has_app_config': self._check_config_files(Path(project_path))
        }


if __name__ == "__main__":
    # Example usage
    detector = SpringProjectDetector()
    
    example_content = {
        "Application.java": """
        package com.example;
        
        import org.springframework.boot.SpringApplication;
        import org.springframework.boot.autoconfigure.SpringBootApplication;
        
        @SpringBootApplication
        public class Application {
            public static void main(String[] args) {
                SpringApplication.run(Application.class, args);
            }
        }
        """,
        "UserController.java": """
        package com.example.controller;
        
        import org.springframework.web.bind.annotation.RestController;
        import org.springframework.web.bind.annotation.GetMapping;
        
        @RestController
        public class UserController {
            @GetMapping("/users")
            public String getUsers() {
                return "users";
            }
        }
        """
    }
    
    project_info = detector.get_spring_project_info("/example/project", example_content)
    print(f"Spring project detected: {project_info['is_spring_project']}")
    if project_info['is_spring_project']:
        print(f"Annotations found: {project_info['spring_annotations_count']}")
        print(f"Component scan packages: {project_info['component_scan_packages']}")