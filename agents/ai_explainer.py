"""
AI Endpoint Explainer Module
Uses OpenAI to analyze and explain what Spring endpoints do, with chunking for large files
"""

import openai
import re
from typing import List, Dict, Optional, Tuple
from dataclasses import dataclass
import tiktoken
from pathlib import Path

from endpoint_extractor import SpringEndpoint


@dataclass
class EndpointExplanation:
    """Represents an AI-generated explanation of an endpoint"""
    endpoint: SpringEndpoint
    explanation: str
    functionality: str
    parameters_explanation: str
    return_value_explanation: str
    dependencies: List[str]
    potential_issues: List[str]
    confidence_score: float


class AIEndpointExplainer:
    """Uses AI to analyze and explain Spring endpoints"""
    
    def __init__(self, api_key: str, model: str = "gpt-4", max_tokens_per_chunk: int = 3000):
        """
        Initialize the AI explainer
        
        Args:
            api_key: OpenAI API key
            model: OpenAI model to use
            max_tokens_per_chunk: Maximum tokens per chunk for large files
        """
        openai.api_key = api_key
        self.model = model
        self.max_tokens_per_chunk = max_tokens_per_chunk
        self.encoding = tiktoken.encoding_for_model(model)
        
        # System prompt for endpoint analysis
        self.system_prompt = """You are an expert Java Spring Boot developer and code analyst. 
        Your task is to analyze Spring REST endpoints and provide comprehensive explanations about their functionality.
        
        For each endpoint, provide:
        1. A clear, concise explanation of what the endpoint does
        2. Detailed explanation of parameters and their purpose
        3. Explanation of the return value and response format
        4. List of dependencies and related classes
        5. Potential issues or improvements
        6. A confidence score (0.0-1.0) for your analysis
        
        Be thorough but concise. Focus on business logic and functionality."""
    
    def explain_endpoints(self, endpoints: List[SpringEndpoint], 
                         java_files_content: Dict[str, str],
                         dependency_graph: Optional[object] = None) -> List[EndpointExplanation]:
        """
        Generate explanations for all endpoints
        
        Args:
            endpoints: List of SpringEndpoint objects
            java_files_content: Dictionary of file contents
            dependency_graph: Optional dependency graph for context
            
        Returns:
            List of EndpointExplanation objects
        """
        explanations = []
        
        for endpoint in endpoints:
            try:
                explanation = self._explain_single_endpoint(
                    endpoint, java_files_content, dependency_graph
                )
                explanations.append(explanation)
            except Exception as e:
                print(f"Error explaining endpoint {endpoint.method_name}: {e}")
                # Create a fallback explanation
                fallback = self._create_fallback_explanation(endpoint, str(e))
                explanations.append(fallback)
        
        return explanations
    
    def _explain_single_endpoint(self, endpoint: SpringEndpoint, 
                                java_files_content: Dict[str, str],
                                dependency_graph: Optional[object] = None) -> EndpointExplanation:
        """Explain a single endpoint using AI"""
        
        # Gather context for the endpoint
        context = self._gather_endpoint_context(endpoint, java_files_content, dependency_graph)
        
        # Create chunks if content is too large
        chunks = self._create_context_chunks(context)
        
        # Analyze each chunk and combine results
        chunk_analyses = []
        for chunk in chunks:
            analysis = self._analyze_chunk(endpoint, chunk)
            if analysis:
                chunk_analyses.append(analysis)
        
        # Combine analyses into final explanation
        final_explanation = self._combine_analyses(endpoint, chunk_analyses)
        
        return final_explanation
    
    def _gather_endpoint_context(self, endpoint: SpringEndpoint, 
                                java_files_content: Dict[str, str],
                                dependency_graph: Optional[object] = None) -> Dict[str, str]:
        """Gather all relevant context for the endpoint"""
        context = {}
        
        # Main endpoint file
        if endpoint.file_path in java_files_content:
            context['main_file'] = java_files_content[endpoint.file_path]
        
        # Related model classes (from parameter types and return type)
        related_types = set()
        
        # Add parameter types
        for param in endpoint.parameters:
            if not self._is_primitive_type(param.type):
                related_types.add(self._extract_base_type(param.type))
        
        # Add return type
        if not self._is_primitive_type(endpoint.return_type):
            related_types.add(self._extract_base_type(endpoint.return_type))
        
        # Find files containing these types
        for file_path, content in java_files_content.items():
            class_name_match = re.search(r'(?:public\\s+)?class\\s+(\\w+)', content)
            if class_name_match:
                class_name = class_name_match.group(1)
                if class_name in related_types:
                    context[f'model_{class_name}'] = content
        
        # Add dependency information if available
        if dependency_graph:
            try:
                # Get dependencies for the endpoint class
                class_full_name = self._get_full_class_name(endpoint, java_files_content)
                if class_full_name:
                    dependencies = dependency_graph.get_dependencies(class_full_name)
                    context['dependencies'] = '\\n'.join(dependencies)
            except Exception:
                pass  # Ignore dependency graph errors
        
        return context
    
    def _create_context_chunks(self, context: Dict[str, str]) -> List[Dict[str, str]]:
        """Split context into chunks based on token limits"""
        chunks = []
        current_chunk = {}
        current_tokens = 0
        
        # Always include main file in first chunk
        if 'main_file' in context:
            main_file_tokens = len(self.encoding.encode(context['main_file']))
            if main_file_tokens <= self.max_tokens_per_chunk:
                current_chunk['main_file'] = context['main_file']
                current_tokens = main_file_tokens
            else:
                # Main file is too large, chunk it separately
                main_file_chunks = self._chunk_large_file(context['main_file'])
                for i, chunk_content in enumerate(main_file_chunks):
                    chunks.append({f'main_file_part_{i}': chunk_content})
        
        # Add other context files
        for key, content in context.items():
            if key == 'main_file':
                continue  # Already handled
            
            content_tokens = len(self.encoding.encode(content))
            
            # If this content would exceed the chunk limit
            if current_tokens + content_tokens > self.max_tokens_per_chunk:
                # Save current chunk if it has content
                if current_chunk:
                    chunks.append(current_chunk)
                    current_chunk = {}
                    current_tokens = 0
                
                # If the content itself is too large, chunk it
                if content_tokens > self.max_tokens_per_chunk:
                    content_chunks = self._chunk_large_file(content)
                    for i, chunk_content in enumerate(content_chunks):
                        chunks.append({f'{key}_part_{i}': chunk_content})
                else:
                    current_chunk[key] = content
                    current_tokens = content_tokens
            else:
                current_chunk[key] = content
                current_tokens += content_tokens
        
        # Add final chunk if it has content
        if current_chunk:
            chunks.append(current_chunk)
        
        return chunks if chunks else [{}]
    
    def _chunk_large_file(self, content: str) -> List[str]:
        """Chunk a large file into smaller pieces"""
        lines = content.split('\\n')
        chunks = []
        current_chunk = []
        current_tokens = 0
        
        for line in lines:
            line_tokens = len(self.encoding.encode(line))
            
            if current_tokens + line_tokens > self.max_tokens_per_chunk:
                if current_chunk:
                    chunks.append('\\n'.join(current_chunk))
                    current_chunk = [line]
                    current_tokens = line_tokens
                else:
                    # Single line is too long, truncate it
                    truncated_line = self._truncate_to_tokens(line, self.max_tokens_per_chunk)
                    chunks.append(truncated_line)
                    current_tokens = 0
            else:
                current_chunk.append(line)
                current_tokens += line_tokens
        
        if current_chunk:
            chunks.append('\\n'.join(current_chunk))
        
        return chunks
    
    def _truncate_to_tokens(self, text: str, max_tokens: int) -> str:
        """Truncate text to fit within token limit"""
        tokens = self.encoding.encode(text)
        if len(tokens) <= max_tokens:
            return text
        
        truncated_tokens = tokens[:max_tokens-10]  # Leave some buffer
        return self.encoding.decode(truncated_tokens) + "... [truncated]"
    
    def _analyze_chunk(self, endpoint: SpringEndpoint, context_chunk: Dict[str, str]) -> Optional[Dict]:
        """Analyze a single context chunk using AI"""
        
        # Prepare the prompt
        prompt = self._create_analysis_prompt(endpoint, context_chunk)
        
        try:
            response = openai.ChatCompletion.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": self.system_prompt},
                    {"role": "user", "content": prompt}
                ],
                max_tokens=1000,
                temperature=0.3
            )
            
            analysis_text = response.choices[0].message.content
            return self._parse_analysis_response(analysis_text)
            
        except Exception as e:
            print(f"Error calling OpenAI API: {e}")
            return None
    
    def _create_analysis_prompt(self, endpoint: SpringEndpoint, context_chunk: Dict[str, str]) -> str:
        """Create analysis prompt for the AI"""
        
        prompt = f"""Analyze this Spring REST endpoint:

**Endpoint Details:**
- Class: {endpoint.class_name}
- Method: {endpoint.method_name}
- HTTP Method: {endpoint.http_method.value}
- Path: {endpoint.full_path}
- Return Type: {endpoint.return_type}

**Parameters:**"""
        
        if endpoint.parameters:
            for param in endpoint.parameters:
                prompt += f"\\n- {param.name} ({param.type}) [@{param.annotation}]"
        else:
            prompt += "\\n- No parameters"
        
        prompt += f"""

**Method Body:**
```java
{endpoint.method_body}
```

**Context Files:**"""
        
        for file_name, content in context_chunk.items():
            # Truncate very long content
            truncated_content = content[:2000] + "..." if len(content) > 2000 else content
            prompt += f"""

**{file_name}:**
```java
{truncated_content}
```"""
        
        prompt += """

Please provide a comprehensive analysis including:
1. What this endpoint does (business logic)
2. Parameter explanations
3. Return value explanation
4. Dependencies and related classes
5. Potential issues or improvements
6. Confidence score (0.0-1.0)

Format your response as:
EXPLANATION: [brief explanation]
FUNCTIONALITY: [detailed functionality]
PARAMETERS: [parameter explanations]
RETURN_VALUE: [return value explanation]
DEPENDENCIES: [list of dependencies]
ISSUES: [potential issues]
CONFIDENCE: [score]"""
        
        return prompt
    
    def _parse_analysis_response(self, response_text: str) -> Dict:
        """Parse the AI response into structured data"""
        
        sections = {
            'explanation': '',
            'functionality': '',
            'parameters': '',
            'return_value': '',
            'dependencies': [],
            'issues': [],
            'confidence': 0.8  # Default confidence
        }
        
        # Extract each section
        patterns = {
            'explanation': r'EXPLANATION:\\s*(.+?)(?=\\n[A-Z_]+:|$)',
            'functionality': r'FUNCTIONALITY:\\s*(.+?)(?=\\n[A-Z_]+:|$)',
            'parameters': r'PARAMETERS:\\s*(.+?)(?=\\n[A-Z_]+:|$)',
            'return_value': r'RETURN_VALUE:\\s*(.+?)(?=\\n[A-Z_]+:|$)',
            'dependencies': r'DEPENDENCIES:\\s*(.+?)(?=\\n[A-Z_]+:|$)',
            'issues': r'ISSUES:\\s*(.+?)(?=\\n[A-Z_]+:|$)',
            'confidence': r'CONFIDENCE:\\s*([0-9.]+)'
        }
        
        for key, pattern in patterns.items():
            match = re.search(pattern, response_text, re.DOTALL | re.IGNORECASE)
            if match:
                value = match.group(1).strip()
                
                if key in ['dependencies', 'issues']:
                    # Split into list
                    sections[key] = [item.strip() for item in value.split('\\n') if item.strip()]
                elif key == 'confidence':
                    try:
                        sections[key] = float(value)
                    except ValueError:
                        sections[key] = 0.8
                else:
                    sections[key] = value
        
        return sections
    
    def _combine_analyses(self, endpoint: SpringEndpoint, chunk_analyses: List[Dict]) -> EndpointExplanation:
        """Combine analyses from multiple chunks into final explanation"""
        
        if not chunk_analyses:
            return self._create_fallback_explanation(endpoint, "No analysis available")
        
        # If only one analysis, use it directly
        if len(chunk_analyses) == 1:
            analysis = chunk_analyses[0]
        else:
            # Combine multiple analyses
            analysis = self._merge_analyses(chunk_analyses)
        
        return EndpointExplanation(
            endpoint=endpoint,
            explanation=analysis.get('explanation', 'No explanation available'),
            functionality=analysis.get('functionality', 'No functionality description available'),
            parameters_explanation=analysis.get('parameters', 'No parameter information available'),
            return_value_explanation=analysis.get('return_value', 'No return value information available'),
            dependencies=analysis.get('dependencies', []),
            potential_issues=analysis.get('issues', []),
            confidence_score=analysis.get('confidence', 0.5)
        )
    
    def _merge_analyses(self, analyses: List[Dict]) -> Dict:
        """Merge multiple analyses into one"""
        merged = {
            'explanation': '',
            'functionality': '',
            'parameters': '',
            'return_value': '',
            'dependencies': [],
            'issues': [],
            'confidence': 0.0
        }
        
        # Combine text fields
        for key in ['explanation', 'functionality', 'parameters', 'return_value']:
            values = [analysis.get(key, '') for analysis in analyses if analysis.get(key)]
            merged[key] = ' '.join(values) if values else ''
        
        # Combine list fields
        for key in ['dependencies', 'issues']:
            all_items = []
            for analysis in analyses:
                all_items.extend(analysis.get(key, []))
            merged[key] = list(set(all_items))  # Remove duplicates
        
        # Average confidence scores
        confidences = [analysis.get('confidence', 0.5) for analysis in analyses]
        merged['confidence'] = sum(confidences) / len(confidences) if confidences else 0.5
        
        return merged
    
    def _create_fallback_explanation(self, endpoint: SpringEndpoint, error_msg: str) -> EndpointExplanation:
        """Create a fallback explanation when AI analysis fails"""
        
        return EndpointExplanation(
            endpoint=endpoint,
            explanation=f"This is a {endpoint.http_method.value} endpoint at {endpoint.full_path}",
            functionality="Functionality analysis unavailable due to processing error.",
            parameters_explanation=self._generate_basic_param_explanation(endpoint),
            return_value_explanation=f"Returns: {endpoint.return_type}",
            dependencies=[],
            potential_issues=[f"Analysis error: {error_msg}"],
            confidence_score=0.1
        )
    
    def _generate_basic_param_explanation(self, endpoint: SpringEndpoint) -> str:
        """Generate basic parameter explanation without AI"""
        if not endpoint.parameters:
            return "No parameters required."
        
        explanations = []
        for param in endpoint.parameters:
            explanations.append(f"- {param.name} ({param.type}): {param.annotation} parameter")
        
        return '\\n'.join(explanations)
    
    def _is_primitive_type(self, type_name: str) -> bool:
        """Check if a type is primitive or standard Java type"""
        primitive_types = {
            'void', 'boolean', 'byte', 'char', 'short', 'int', 'long', 'float', 'double',
            'String', 'Boolean', 'Byte', 'Character', 'Short', 'Integer', 'Long', 
            'Float', 'Double', 'Object', 'List', 'Set', 'Map', 'Collection',
            'ResponseEntity', 'HttpServletRequest', 'HttpServletResponse'
        }
        
        base_type = self._extract_base_type(type_name)
        return base_type in primitive_types or base_type.startswith('java.')
    
    def _extract_base_type(self, type_name: str) -> str:
        """Extract base type from generic types"""
        # Remove generics
        base_type = re.sub(r'<[^>]*>', '', type_name)
        # Remove array brackets
        base_type = re.sub(r'\\[\\]', '', base_type)
        return base_type.strip()
    
    def _get_full_class_name(self, endpoint: SpringEndpoint, java_files_content: Dict[str, str]) -> Optional[str]:
        """Get full class name including package"""
        if endpoint.file_path in java_files_content:
            content = java_files_content[endpoint.file_path]
            package_match = re.search(r'package\\s+([\\w\\.]+)\\s*;', content)
            if package_match:
                package = package_match.group(1)
                return f"{package}.{endpoint.class_name}"
        
        return endpoint.class_name
    
    def export_explanations(self, explanations: List[EndpointExplanation], output_path: str) -> None:
        """Export explanations to a file"""
        
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write("# Spring Endpoint Analysis Report\\n\\n")
            
            for explanation in explanations:
                endpoint = explanation.endpoint
                
                f.write(f"## {endpoint.http_method.value} {endpoint.full_path}\\n\\n")
                f.write(f"**Class:** {endpoint.class_name}\\n")
                f.write(f"**Method:** {endpoint.method_name}\\n")
                f.write(f"**Confidence:** {explanation.confidence_score:.2f}\\n\\n")
                
                f.write(f"### Explanation\\n{explanation.explanation}\\n\\n")
                f.write(f"### Functionality\\n{explanation.functionality}\\n\\n")
                f.write(f"### Parameters\\n{explanation.parameters_explanation}\\n\\n")
                f.write(f"### Return Value\\n{explanation.return_value_explanation}\\n\\n")
                
                if explanation.dependencies:
                    f.write(f"### Dependencies\\n")
                    for dep in explanation.dependencies:
                        f.write(f"- {dep}\\n")
                    f.write("\\n")
                
                if explanation.potential_issues:
                    f.write(f"### Potential Issues\\n")
                    for issue in explanation.potential_issues:
                        f.write(f"- {issue}\\n")
                    f.write("\\n")
                
                f.write("---\\n\\n")


if __name__ == "__main__":
    # Example usage (requires OpenAI API key)
    # explainer = AIEndpointExplainer("your-openai-api-key")
    print("AI Endpoint Explainer initialized")
    print("Use explain_endpoints() method to analyze endpoints")