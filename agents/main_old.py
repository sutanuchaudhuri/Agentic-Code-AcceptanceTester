"""
Comprehensive Acceptance Test Generator
Main orchestrator script that coordinates all components for complete acceptance test automation.
Supports both CLI and web interface modes.
"""

import os
import sys
import argparse
from pathlib import Path
from typing import Dict, List, Optional
import json

# Import our enhanced modules
from java_extractor import JavaFileExtractor
from enhanced_spring_scanner import EnhancedSpringScanner
from knowledge_store import KnowledgeStore
from gherkin_generator import GherkinFeatureGenerator
from cucumber_framework import CucumberFrameworkSetup
from step_definition_generator import StepDefinitionGenerator
from test_execution_agent import TestExecutionAgent
from test_analyzer import TestAnalyzer
from web_interface import WebInterface


class AcceptanceTestGenerator:
    """Main coordinator class for comprehensive acceptance test generation"""
    
    def __init__(self, openai_api_key: str, output_dir: str = "./output"):
        """
        Initialize the acceptance test generator
        
        Args:
            openai_api_key: OpenAI API key for AI-powered generation
            output_dir: Directory for output files
        """
        self.openai_api_key = openai_api_key
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)
        
        # Initialize core components
        self.knowledge_store = KnowledgeStore()
        self.scanner = EnhancedSpringScanner(openai_api_key, self.knowledge_store)
        self.gherkin_generator = GherkinFeatureGenerator(openai_api_key, self.knowledge_store)
        self.cucumber_framework = CucumberFrameworkSetup(openai_api_key, self.knowledge_store)
        self.step_generator = StepDefinitionGenerator(openai_api_key, self.knowledge_store)
        self.execution_agent = TestExecutionAgent(openai_api_key, self.knowledge_store, self.step_generator)
        self.analyzer = TestAnalyzer(
            openai_api_key, self.knowledge_store, self.execution_agent,
            self.step_generator, self.gherkin_generator, self.scanner
        )
        
        # Initialize web interface
        self.web_interface = WebInterface(openai_api_key)
    
    def generate_complete_tests(self, project_path: str, max_improvement_cycles: int = 3) -> Dict:
        """
        Perform complete analysis of a Java Spring project
        
        Args:
            project_path: Path to the Java project to analyze
            output_dir: Directory to save outputs (default: project_path + "_analysis")
            create_minimal: Whether to create minimal project subset
            explain_endpoints: Whether to generate AI explanations
            
        Returns:
            Dictionary containing analysis results
        """
        
        print(f"🔍 Starting analysis of project: {project_path}")
        
        # Validate project path
        if not Path(project_path).exists():
            return {'success': False, 'error': f"Project path does not exist: {project_path}"}
        
        # Set up output directory
        if not output_dir:
            output_dir = f"{project_path}_analysis"
        
        output_path = Path(output_dir)
        output_path.mkdir(parents=True, exist_ok=True)
        
        results = {
            'success': True,
            'project_path': project_path,
            'output_dir': str(output_path),
            'stages': {}
        }
        
        try:
            # Stage 1: Extract Java files
            print("📁 Step 1: Extracting Java files...")
            java_files = self._extract_java_files(project_path)
            results['stages']['java_extraction'] = {
                'files_found': len(java_files),
                'file_list': [str(f) for f in java_files]
            }
            print(f"   Found {len(java_files)} Java files")
            
            # Stage 2: Create file content mapping
            print("📝 Step 2: Creating file content mapping...")
            file_contents = self._create_content_mapping(project_path)
            results['stages']['content_mapping'] = {
                'files_mapped': len(file_contents),
                'total_size': sum(len(content) for content in file_contents.values())
            }
            print(f"   Mapped {len(file_contents)} files")
            
            # Stage 3: Build code structure graph
            print("🌳 Step 3: Building code structure graph...")
            dependency_info = self._build_code_structure(file_contents)
            results['stages']['code_structure'] = dependency_info
            print(f"   Created dependency graph with {dependency_info['total_classes']} classes")
            
            # Stage 4: Detect Spring project
            print("🍃 Step 4: Detecting Spring project...")
            spring_info = self._detect_spring_project(project_path, file_contents)
            results['stages']['spring_detection'] = spring_info
            
            if not spring_info['is_spring_project']:
                print("   ❌ Not a Spring project - analysis will be limited")
                return results
            
            print(f"   ✅ Spring project confirmed ({spring_info['spring_annotations_count']} annotations found)")
            
            # Stage 5: Extract endpoints
            print("🔌 Step 5: Extracting REST endpoints...")
            endpoints_info = self._extract_endpoints(file_contents)
            results['stages']['endpoint_extraction'] = endpoints_info
            print(f"   Found {endpoints_info['endpoint_count']} endpoints")
            
            if endpoints_info['endpoint_count'] == 0:
                print("   ❌ No endpoints found - skipping minimal project creation")
                return results
            
            # Stage 6: Create minimal project (if requested)
            if create_minimal:
                print("📦 Step 6: Creating minimal project...")
                minimal_info = self._create_minimal_project(
                    project_path, output_path, endpoints_info['endpoints']
                )
                results['stages']['minimal_project'] = minimal_info
                print(f"   Created minimal project with {minimal_info['files_copied']} files")
                
                # Stage 7: Validate compilation
                print("⚙️ Step 7: Validating compilation...")
                compilation_info = self._validate_compilation(minimal_info['output_path'])
                results['stages']['compilation'] = compilation_info
                
                if compilation_info['success']:
                    print("   ✅ Minimal project compiles successfully")
                else:
                    print("   ❌ Compilation issues found - attempting fixes...")
                    fix_info = self._attempt_compilation_fixes(
                        minimal_info['output_path'], compilation_info
                    )
                    results['stages']['compilation_fixes'] = fix_info
            
            # Stage 8: Generate AI explanations (if requested and API key available)
            if explain_endpoints and self.ai_explainer:
                print("🤖 Step 8: Generating AI explanations...")
                explanation_info = self._generate_explanations(
                    endpoints_info['endpoints'], file_contents, output_path
                )
                results['stages']['ai_explanations'] = explanation_info
                print(f"   Generated explanations for {explanation_info['explanations_count']} endpoints")
            elif explain_endpoints:
                print("   ⚠️ Skipping AI explanations (no OpenAI API key provided)")
            
            # Generate final report
            print("📊 Step 9: Generating analysis report...")
            self._generate_final_report(results, output_path)
            print(f"   Analysis complete! Results saved to: {output_path}")
            
        except Exception as e:
            print(f"❌ Error during analysis: {e}")
            results['success'] = False
            results['error'] = str(e)
        
        return results
    
    def _extract_java_files(self, project_path: str) -> List[Path]:
        """Extract all Java files from the project"""
        self.java_extractor.project_path = Path(project_path)
        return self.java_extractor.extract_java_files()
    
    def _create_content_mapping(self, project_path: str) -> Dict[str, str]:
        """Create mapping of file paths to contents"""
        return self.java_extractor.create_file_content_mapping()
    
    def _build_code_structure(self, file_contents: Dict[str, str]) -> Dict:
        """Build code structure and dependency graph"""
        # Parse all Java classes
        java_classes = []
        for file_path, content in file_contents.items():
            java_class = self.code_graph.parse_java_class(file_path, content)
            java_classes.append(java_class)
        
        # Build package tree
        package_tree = self.code_graph.build_package_tree(java_classes)
        
        # Build dependency graph
        dependency_graph = self.code_graph.build_dependency_graph(java_classes)
        
        return {
            'total_classes': len(java_classes),
            'package_tree': package_tree,
            'dependency_count': dependency_graph.number_of_edges(),
            'circular_dependencies': len(self.code_graph.get_strongly_connected_components())
        }
    
    def _detect_spring_project(self, project_path: str, file_contents: Dict[str, str]) -> Dict:
        """Detect if project is a Spring project"""
        return self.spring_detector.get_spring_project_info(project_path, file_contents)
    
    def _extract_endpoints(self, file_contents: Dict[str, str]) -> Dict:
        """Extract REST endpoints from Spring controllers"""
        endpoints = self.endpoint_extractor.extract_endpoints(file_contents)
        summary = self.endpoint_extractor.get_endpoint_summary(endpoints)
        
        return {
            'endpoint_count': len(endpoints),
            'endpoints': endpoints,
            'summary': summary
        }
    
    def _create_minimal_project(self, project_path: str, output_path: Path, endpoints: List) -> Dict:
        """Create minimal project subset"""
        minimal_output = output_path / "minimal_project"
        
        return self.project_creator.create_minimal_project(
            project_path, endpoints, self.code_graph, 
            self.java_extractor.file_contents, str(minimal_output)
        )
    
    def _validate_compilation(self, project_path: str) -> Dict:
        """Validate project compilation"""
        return self.compilation_validator.validate_project_compilation(project_path)
    
    def _attempt_compilation_fixes(self, project_path: str, compilation_result: Dict) -> Dict:
        """Attempt to fix compilation issues"""
        return self.compilation_validator.fix_common_compilation_issues(
            project_path, compilation_result
        )
    
    def _generate_explanations(self, endpoints: List, file_contents: Dict[str, str], 
                             output_path: Path) -> Dict:
        """Generate AI explanations for endpoints"""
        explanations = self.ai_explainer.explain_endpoints(
            endpoints, file_contents, self.code_graph
        )
        
        # Export explanations
        report_path = output_path / "endpoint_explanations.md"
        self.ai_explainer.export_explanations(explanations, str(report_path))
        
        return {
            'explanations_count': len(explanations),
            'average_confidence': sum(e.confidence_score for e in explanations) / len(explanations) if explanations else 0,
            'report_path': str(report_path)
        }
    
    def _generate_final_report(self, results: Dict, output_path: Path) -> None:
        """Generate final analysis report"""
        
        # Save JSON report
        json_report_path = output_path / "analysis_report.json"
        with open(json_report_path, 'w', encoding='utf-8') as f:
            # Convert non-serializable objects to strings
            serializable_results = self._make_serializable(results)
            json.dump(serializable_results, f, indent=2, default=str)
        
        # Generate markdown summary
        md_report_path = output_path / "analysis_summary.md"
        with open(md_report_path, 'w', encoding='utf-8') as f:
            f.write(self._generate_markdown_summary(results))
    
    def _make_serializable(self, obj):
        """Convert objects to JSON-serializable format"""
        if hasattr(obj, '__dict__'):
            return {k: self._make_serializable(v) for k, v in obj.__dict__.items()}
        elif isinstance(obj, dict):
            return {k: self._make_serializable(v) for k, v in obj.items()}
        elif isinstance(obj, list):
            return [self._make_serializable(item) for item in obj]
        elif hasattr(obj, 'value'):  # Handle enums
            return obj.value
        else:
            return obj
    
    def _generate_markdown_summary(self, results: Dict) -> str:
        """Generate markdown summary report"""
        
        md = f"""# Java Spring Project Analysis Report

## Project Information
- **Project Path:** {results['project_path']}
- **Analysis Date:** {Path().cwd()}
- **Output Directory:** {results['output_dir']}
- **Analysis Status:** {'✅ Success' if results['success'] else '❌ Failed'}

## Analysis Results

### 1. Java File Extraction
- **Files Found:** {results['stages'].get('java_extraction', {}).get('files_found', 0)}

### 2. Code Structure
- **Total Classes:** {results['stages'].get('code_structure', {}).get('total_classes', 0)}
- **Dependencies:** {results['stages'].get('code_structure', {}).get('dependency_count', 0)}
- **Circular Dependencies:** {results['stages'].get('code_structure', {}).get('circular_dependencies', 0)}

### 3. Spring Detection
"""
        
        spring_info = results['stages'].get('spring_detection', {})
        if spring_info.get('is_spring_project'):
            md += f"""- **Status:** ✅ Spring Project Detected
- **Spring Annotations:** {spring_info.get('spring_annotations_count', 0)}
- **Spring Imports:** {spring_info.get('spring_imports_count', 0)}
- **Build Configuration:** {'✅' if spring_info.get('has_build_config') else '❌'}
- **Application Configuration:** {'✅' if spring_info.get('has_app_config') else '❌'}

### 4. REST Endpoints"""
            
            endpoint_info = results['stages'].get('endpoint_extraction', {})
            md += f"""
- **Total Endpoints:** {endpoint_info.get('endpoint_count', 0)}

"""
            
            if endpoint_info.get('summary', {}).get('by_http_method'):
                md += "#### Endpoints by HTTP Method\n"
                for method, count in endpoint_info['summary']['by_http_method'].items():
                    md += f"- **{method}:** {count}\n"
            
            if 'minimal_project' in results['stages']:
                minimal_info = results['stages']['minimal_project']
                md += f"""
### 5. Minimal Project Creation
- **Status:** {'✅ Success' if minimal_info.get('success') else '❌ Failed'}
- **Files Copied:** {minimal_info.get('files_copied', 0)}
- **Java Files:** {minimal_info.get('java_files', 0)}
- **Main Class Created:** {'✅' if minimal_info.get('main_class_created') else '❌'}

"""
            
            if 'compilation' in results['stages']:
                comp_info = results['stages']['compilation']
                md += f"""### 6. Compilation Validation
- **Status:** {'✅ Success' if comp_info.get('success') else '❌ Failed'}
- **Build Tool:** {comp_info.get('build_tool', 'Unknown')}

"""
            
            if 'ai_explanations' in results['stages']:
                ai_info = results['stages']['ai_explanations']
                md += f"""### 7. AI Explanations
- **Explanations Generated:** {ai_info.get('explanations_count', 0)}
- **Average Confidence:** {ai_info.get('average_confidence', 0):.2f}
- **Report Location:** {ai_info.get('report_path', 'N/A')}

"""
        else:
            md += "- **Status:** ❌ Not a Spring Project\n\n"
        
        return md


def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(description='Analyze Java Spring projects')
    parser.add_argument('project_path', help='Path to the Java project to analyze')
    parser.add_argument('-o', '--output', help='Output directory for analysis results')
    parser.add_argument('--no-minimal', action='store_true', help='Skip minimal project creation')
    parser.add_argument('--no-ai', action='store_true', help='Skip AI explanations')
    parser.add_argument('--openai-key', help='OpenAI API key for endpoint explanations')
    
    args = parser.parse_args()
    
    # Get OpenAI API key from argument or environment
    openai_key = args.openai_key or os.environ.get('OPENAI_API_KEY')
    
    if not args.no_ai and not openai_key:
        print("⚠️ Warning: No OpenAI API key provided. AI explanations will be skipped.")
        print("   Set OPENAI_API_KEY environment variable or use --openai-key argument.")
    
    # Initialize analyzer
    analyzer = SpringProjectAnalyzer(openai_key)
    
    # Run analysis
    results = analyzer.analyze_project(
        project_path=args.project_path,
        output_dir=args.output,
        create_minimal=not args.no_minimal,
        explain_endpoints=not args.no_ai and openai_key is not None
    )
    
    # Print results
    if results['success']:
        print(f"\n🎉 Analysis completed successfully!")
        print(f"📊 Results saved to: {results['output_dir']}")
    else:
        print(f"\n❌ Analysis failed: {results.get('error', 'Unknown error')}")
        sys.exit(1)


if __name__ == "__main__":
    main()