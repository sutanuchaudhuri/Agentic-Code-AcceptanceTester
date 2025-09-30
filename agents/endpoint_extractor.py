"""
Spring Endpoint Extractor Module
Extracts REST endpoints from Spring Boot applications
"""

import re
from typing import List, Dict, Set, Optional, Tuple
from dataclasses import dataclass
from enum import Enum


class HttpMethod(Enum):
    GET = "GET"
    POST = "POST"
    PUT = "PUT"
    DELETE = "DELETE"
    PATCH = "PATCH"
    OPTIONS = "OPTIONS"
    HEAD = "HEAD"


@dataclass
class EndpointParameter:
    """Represents a parameter in an endpoint method"""
    name: str
    type: str
    annotation: str  # @RequestParam, @PathVariable, @RequestBody, etc.
    required: bool = True
    default_value: Optional[str] = None


@dataclass
class SpringEndpoint:
    """Represents a Spring REST endpoint"""
    class_name: str
    method_name: str
    http_method: HttpMethod
    path: str
    full_path: str  # Including class-level mapping
    parameters: List[EndpointParameter]
    return_type: str
    file_path: str
    line_number: int
    annotations: List[str]
    method_body: str
    consumes: List[str] = None  # Content types consumed
    produces: List[str] = None  # Content types produced


class SpringEndpointExtractor:
    """Extracts REST endpoints from Spring applications"""
    
    def __init__(self):
        self.mapping_annotations = {
            'RequestMapping': None,
            'GetMapping': HttpMethod.GET,
            'PostMapping': HttpMethod.POST,
            'PutMapping': HttpMethod.PUT,
            'DeleteMapping': HttpMethod.DELETE,
            'PatchMapping': HttpMethod.PATCH
        }
        
        self.parameter_annotations = {
            'RequestParam', 'PathVariable', 'RequestBody', 'RequestHeader',
            'RequestPart', 'SessionAttribute', 'ModelAttribute'
        }
    
    def extract_endpoints(self, java_files_content: Dict[str, str]) -> List[SpringEndpoint]:
        """
        Extract all REST endpoints from Java files
        
        Args:
            java_files_content: Dictionary of file paths to contents
            
        Returns:
            List of SpringEndpoint objects
        """
        endpoints = []
        
        for file_path, content in java_files_content.items():
            if self._is_controller_class(content):
                class_endpoints = self._extract_class_endpoints(file_path, content)
                endpoints.extend(class_endpoints)
        
        return endpoints
    
    def _is_controller_class(self, content: str) -> bool:
        """Check if the class is a Spring controller"""
        return '@Controller' in content or '@RestController' in content
    
    def _extract_class_endpoints(self, file_path: str, content: str) -> List[SpringEndpoint]:
        """Extract endpoints from a controller class"""
        endpoints = []
        
        # Extract class name
        class_match = re.search(r'(?:public\s+)?class\s+(\w+)', content)
        class_name = class_match.group(1) if class_match else "UnknownClass"
        
        # Extract class-level RequestMapping
        class_path = self._extract_class_level_mapping(content)
        
        # Find all methods with mapping annotations
        method_pattern = r'(@(?:' + '|'.join(self.mapping_annotations.keys()) + r')[^}]*?)\s+(?:public\s+)?([^{]+?)\s*\{([^}]*(?:\{[^}]*\}[^}]*)*)\}'
        
        for match in re.finditer(method_pattern, content, re.DOTALL):
            annotation_block = match.group(1)
            method_signature = match.group(2)
            method_body = match.group(3)
            
            # Get line number (approximate)
            line_number = content[:match.start()].count('\n') + 1
            
            endpoint = self._parse_endpoint_method(
                class_name, file_path, annotation_block, 
                method_signature, method_body, class_path, line_number
            )
            
            if endpoint:
                endpoints.append(endpoint)
        
        return endpoints
    
    def _extract_class_level_mapping(self, content: str) -> str:
        """Extract class-level RequestMapping path"""
        class_mapping_pattern = r'@RequestMapping\s*\([^)]*(?:value\s*=\s*["\']([^"\']+)["\']|["\']([^"\']+)["\'])[^)]*\)'
        match = re.search(class_mapping_pattern, content)
        
        if match:
            return match.group(1) or match.group(2) or ""
        return ""
    
    def _parse_endpoint_method(self, class_name: str, file_path: str, annotation_block: str, 
                              method_signature: str, method_body: str, class_path: str, 
                              line_number: int) -> Optional[SpringEndpoint]:
        """Parse a single endpoint method"""
        
        # Extract method name and return type
        method_match = re.search(r'([\w<>\[\]]+)\s+(\w+)\s*\([^)]*\)', method_signature)
        if not method_match:
            return None
        
        return_type = method_match.group(1)
        method_name = method_match.group(2)
        
        # Extract HTTP method and path from annotation
        http_method, path = self._extract_mapping_info(annotation_block)
        if not http_method or path is None:
            return None
        
        # Combine class and method paths
        full_path = self._combine_paths(class_path, path)
        
        # Extract parameters
        parameters = self._extract_method_parameters(method_signature)
        
        # Extract additional annotations
        annotations = re.findall(r'@(\w+)', annotation_block)
        
        # Extract consumes and produces
        consumes = self._extract_annotation_array_value(annotation_block, 'consumes')
        produces = self._extract_annotation_array_value(annotation_block, 'produces')
        
        return SpringEndpoint(
            class_name=class_name,
            method_name=method_name,
            http_method=http_method,
            path=path,
            full_path=full_path,
            parameters=parameters,
            return_type=return_type,
            file_path=file_path,
            line_number=line_number,
            annotations=annotations,
            method_body=method_body.strip(),
            consumes=consumes,
            produces=produces
        )
    
    def _extract_mapping_info(self, annotation_block: str) -> Tuple[Optional[HttpMethod], Optional[str]]:
        """Extract HTTP method and path from mapping annotation"""
        
        for annotation, default_method in self.mapping_annotations.items():
            pattern = f'@{annotation}\\s*\\([^)]*'
            match = re.search(pattern, annotation_block)
            
            if match:
                full_annotation = match.group(0)
                
                # Extract path/value
                path_patterns = [
                    r'(?:value|path)\s*=\s*["\']([^"\']+)["\']',
                    r'["\']([^"\']+)["\']'  # Default value
                ]
                
                path = ""
                for path_pattern in path_patterns:
                    path_match = re.search(path_pattern, full_annotation)
                    if path_match:
                        path = path_match.group(1)
                        break
                
                # Extract HTTP method (for RequestMapping)
                if annotation == 'RequestMapping':
                    method_pattern = r'method\s*=\s*RequestMethod\.(\w+)'
                    method_match = re.search(method_pattern, full_annotation)
                    if method_match:
                        try:
                            http_method = HttpMethod(method_match.group(1))
                        except ValueError:
                            http_method = HttpMethod.GET  # Default
                    else:
                        http_method = HttpMethod.GET  # Default for RequestMapping
                else:
                    http_method = default_method
                
                return http_method, path
        
        return None, None
    
    def _extract_method_parameters(self, method_signature: str) -> List[EndpointParameter]:
        """Extract parameters from method signature"""
        parameters = []
        
        # Extract parameter list
        param_match = re.search(r'\(([^)]*)\)', method_signature)
        if not param_match or not param_match.group(1).strip():
            return parameters
        
        param_list = param_match.group(1)
        
        # Split parameters (handle generic types)
        param_parts = self._split_parameters(param_list)
        
        for param_part in param_parts:
            param_part = param_part.strip()
            if not param_part:
                continue
            
            # Extract annotation, type, and name
            annotation_match = re.search(r'@(\w+)(?:\([^)]*\))?\s+', param_part)
            annotation = annotation_match.group(1) if annotation_match else ""
            
            # Remove annotation from parameter part
            if annotation_match:
                param_part = param_part[annotation_match.end():]
            
            # Extract type and name
            type_name_match = re.search(r'([\w<>\[\]\.]+)\s+(\w+)', param_part)
            if type_name_match:
                param_type = type_name_match.group(1)
                param_name = type_name_match.group(2)
                
                # Determine if required (RequestParam default is true)
                required = True
                if annotation == "RequestParam":
                    required_match = re.search(r'required\s*=\s*false', annotation_match.group(0) if annotation_match else "")
                    required = not bool(required_match)
                
                parameters.append(EndpointParameter(
                    name=param_name,
                    type=param_type,
                    annotation=annotation,
                    required=required
                ))
        
        return parameters
    
    def _split_parameters(self, param_list: str) -> List[str]:
        """Split parameter list handling generic types and nested brackets"""
        parameters = []
        current_param = ""
        bracket_count = 0
        angle_bracket_count = 0
        
        for char in param_list:
            if char == ',' and bracket_count == 0 and angle_bracket_count == 0:
                parameters.append(current_param.strip())
                current_param = ""
            else:
                current_param += char
                if char == '(':
                    bracket_count += 1
                elif char == ')':
                    bracket_count -= 1
                elif char == '<':
                    angle_bracket_count += 1
                elif char == '>':
                    angle_bracket_count -= 1
        
        if current_param.strip():
            parameters.append(current_param.strip())
        
        return parameters
    
    def _combine_paths(self, class_path: str, method_path: str) -> str:
        """Combine class-level and method-level paths"""
        if not class_path and not method_path:
            return "/"
        
        class_path = class_path.strip('/')
        method_path = method_path.strip('/')
        
        if class_path and method_path:
            return f"/{class_path}/{method_path}"
        elif class_path:
            return f"/{class_path}"
        elif method_path:
            return f"/{method_path}"
        else:
            return "/"
    
    def _extract_annotation_array_value(self, annotation_block: str, attribute: str) -> List[str]:
        """Extract array values from annotation attributes like consumes or produces"""
        pattern = f'{attribute}\\s*=\\s*{{([^}}]+)}}'
        match = re.search(pattern, annotation_block)
        
        if match:
            values_str = match.group(1)
            values = [v.strip().strip('"\'') for v in values_str.split(',')]
            return [v for v in values if v]
        
        # Check for single value
        pattern = f'{attribute}\\s*=\\s*["\']([^"\']+)["\']'
        match = re.search(pattern, annotation_block)
        if match:
            return [match.group(1)]
        
        return []
    
    def get_endpoint_summary(self, endpoints: List[SpringEndpoint]) -> Dict:
        """
        Get a summary of extracted endpoints
        
        Args:
            endpoints: List of SpringEndpoint objects
            
        Returns:
            Dictionary containing endpoint statistics
        """
        summary = {
            'total_endpoints': len(endpoints),
            'by_http_method': {},
            'by_controller': {},
            'unique_paths': set(),
            'endpoints_with_params': 0,
            'endpoints_with_body': 0
        }
        
        for endpoint in endpoints:
            # Count by HTTP method
            method = endpoint.http_method.value
            summary['by_http_method'][method] = summary['by_http_method'].get(method, 0) + 1
            
            # Count by controller
            controller = endpoint.class_name
            summary['by_controller'][controller] = summary['by_controller'].get(controller, 0) + 1
            
            # Collect unique paths
            summary['unique_paths'].add(endpoint.full_path)
            
            # Count endpoints with parameters
            if endpoint.parameters:
                summary['endpoints_with_params'] += 1
                
                # Count endpoints with request body
                if any(param.annotation == 'RequestBody' for param in endpoint.parameters):
                    summary['endpoints_with_body'] += 1
        
        summary['unique_paths'] = list(summary['unique_paths'])
        return summary


if __name__ == "__main__":
    # Example usage
    extractor = SpringEndpointExtractor()
    
    example_content = {
        "UserController.java": """
        package com.example.controller;
        
        import org.springframework.web.bind.annotation.*;
        
        @RestController
        @RequestMapping("/api/users")
        public class UserController {
            
            @GetMapping
            public List<User> getAllUsers() {
                return userService.findAll();
            }
            
            @GetMapping("/{id}")
            public User getUser(@PathVariable Long id) {
                return userService.findById(id);
            }
            
            @PostMapping
            public User createUser(@RequestBody User user) {
                return userService.save(user);
            }
            
            @PutMapping("/{id}")
            public User updateUser(@PathVariable Long id, @RequestBody User user) {
                return userService.update(id, user);
            }
        }
        """
    }
    
    endpoints = extractor.extract_endpoints(example_content)
    print(f"Found {len(endpoints)} endpoints:")
    for endpoint in endpoints:
        print(f"  {endpoint.http_method.value} {endpoint.full_path} -> {endpoint.method_name}")
    
    summary = extractor.get_endpoint_summary(endpoints)
    print(f"\\nSummary: {summary}")