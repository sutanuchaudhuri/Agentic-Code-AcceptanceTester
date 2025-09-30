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
from dependency_analyzer import DependencyAnalyzer
from mock_framework_ui import MockFrameworkUI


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
        
        # Initialize dependency analysis and mock framework
        self.dependency_analyzer = DependencyAnalyzer(openai_api_key, self.knowledge_store)
        
        # Initialize web interface
        self.web_interface = WebInterface(openai_api_key)
        self.mock_framework_ui = MockFrameworkUI(self.knowledge_store, openai_api_key)
    
    def generate_complete_tests(self, project_path: str, max_improvement_cycles: int = 3) -> Dict:
        """
        Complete end-to-end acceptance test generation workflow
        
        Args:
            project_path: Path to Spring Boot project
            max_improvement_cycles: Maximum improvement cycles to run
            
        Returns:
            Dict: Complete analysis results
        """
        print(f"🚀 Starting complete acceptance test generation for: {project_path}")
        
        try:
            # Step 1: Enhanced Spring Scanning
            print("\n📊 Step 1: Scanning Spring Boot project...")
            scan_result = self.scanner.scan_repository(project_path)
            controllers = scan_result['controllers']
            models = scan_result['models']
            
            print(f"   ✅ Found {len(controllers)} controllers")
            print(f"   ✅ Found {len(models)} models")
            print(f"   ✅ Discovered {sum(len(c.endpoints) for c in controllers)} endpoints")
            
            # Step 1.5: Comprehensive Dependency Analysis
            print("\n🔍 Step 1.5: Analyzing dependencies and generating mocks...")
            dependency_analysis = self.dependency_analyzer.analyze_project_dependencies(project_path)
            
            print(f"   ✅ Found {len(dependency_analysis['dependencies'])} dependencies")
            print(f"   ✅ Identified {len(dependency_analysis['spring_components'])} Spring components")
            print(f"   ✅ Discovered {len(dependency_analysis['external_integrations'])} external integrations")
            print(f"   ✅ Generated {len(dependency_analysis['mock_configurations'])} mock configurations")
            
            # Step 2: Gherkin Feature Generation
            print("\n🎯 Step 2: Generating Gherkin features with AI...")
            features_result = self.gherkin_generator.generate_features_for_project(
                controllers, models, str(self.output_dir)
            )
            
            print(f"   ✅ Generated {len(features_result['features'])} feature files")
            print(f"   ✅ Created {features_result['total_scenarios']} scenarios")
            
            # Step 3: Cucumber Framework Setup
            print("\n🔧 Step 3: Setting up Cucumber test framework...")
            framework_result = self.cucumber_framework.setup_test_framework(
                project_path, features_result['features'], controllers, models, str(self.output_dir)
            )
            
            print(f"   ✅ Created complete test project structure")
            print(f"   ✅ Generated Cucumber runner and configuration")
            
            # Step 4: Step Definition Generation
            print("\n⚙️ Step 4: Generating complete step definitions...")
            step_result = self.step_generator.generate_all_step_definitions(
                features_result['features'], controllers, models, 
                str(self.output_dir / "src/test/java")
            )
            
            print(f"   ✅ Generated {step_result['total_steps_generated']} step definitions")
            print(f"   ✅ Created {len(step_result['step_definition_files'])} step definition files")
            
            # Step 5: Test Execution
            print("\n🧪 Step 5: Executing tests with intelligent error handling...")
            execution_result = self.execution_agent.execute_tests(str(self.output_dir))
            
            print(f"   ✅ Executed {execution_result.total_scenarios} scenarios")
            print(f"   ✅ Success rate: {(execution_result.passed_scenarios / execution_result.total_scenarios * 100):.1f}%")
            print(f"   ✅ Applied {len(execution_result.auto_fixes_applied)} auto-fixes")
            
            # Step 6: Analysis and Iterative Improvement
            print("\n📈 Step 6: Analyzing results and applying improvements...")
            analysis_result = self.analyzer.analyze_and_improve_iteratively(
                project_path, str(self.output_dir), max_cycles=max_improvement_cycles
            )
            
            print(f"   ✅ Overall quality score: {analysis_result.overall_score:.1f}%")
            print(f"   ✅ Test coverage: {analysis_result.coverage_percentage:.1f}%")
            print(f"   ✅ Completed {analysis_result.cycle_number} improvement cycles")
            print(f"   ✅ Implemented {len(analysis_result.implemented_improvements)} improvements")
            
            # Create comprehensive summary
            summary = {
                'project_path': project_path,
                'output_directory': str(self.output_dir),
                'timestamp': analysis_result.timestamp,
                'scanning': {
                    'controllers_found': len(controllers),
                    'models_found': len(models),
                    'endpoints_discovered': sum(len(c.endpoints) for c in controllers)
                },
                'dependency_analysis': {
                    'dependencies_found': len(dependency_analysis['dependencies']),
                    'spring_components': len(dependency_analysis['spring_components']),
                    'external_integrations': len(dependency_analysis['external_integrations']),
                    'database_dependencies': len(dependency_analysis['database_dependencies']),
                    'mock_configurations_generated': len(dependency_analysis['mock_configurations']),
                    'application_context': dependency_analysis['application_context'],
                    'test_infrastructure_needed': dependency_analysis['test_infrastructure_needed']
                },
                'feature_generation': {
                    'features_generated': len(features_result['features']),
                    'scenarios_created': features_result['total_scenarios'],
                    'feature_files': features_result['feature_files']
                },
                'framework_setup': {
                    'test_structure_created': True,
                    'runner_generated': True,
                    'maven_config_created': True
                },
                'step_generation': {
                    'total_steps_generated': step_result['total_steps_generated'],
                    'step_definition_files': step_result['step_definition_files'],
                    'categories': step_result['categories']
                },
                'test_execution': {
                    'total_scenarios': execution_result.total_scenarios,
                    'passed_scenarios': execution_result.passed_scenarios,
                    'failed_scenarios': execution_result.failed_scenarios,
                    'success_rate': (execution_result.passed_scenarios / execution_result.total_scenarios * 100) if execution_result.total_scenarios > 0 else 0,
                    'auto_fixes_applied': execution_result.auto_fixes_applied,
                    'duration_ms': execution_result.total_duration_ms
                },
                'analysis': {
                    'overall_score': analysis_result.overall_score,
                    'coverage_percentage': analysis_result.coverage_percentage,
                    'quality_score': analysis_result.quality_score,
                    'performance_score': analysis_result.performance_score,
                    'maintainability_score': analysis_result.maintainability_score,
                    'improvement_cycles': analysis_result.cycle_number,
                    'implemented_improvements': analysis_result.implemented_improvements,
                    'recommendations': analysis_result.recommendations
                }
            }
            
            # Save comprehensive results
            results_file = self.output_dir / "complete_analysis_results.json"
            with open(results_file, 'w', encoding='utf-8') as f:
                json.dump(summary, f, indent=2, ensure_ascii=False)
            
            print(f"\n🎉 Complete acceptance test generation finished successfully!")
            print(f"📁 Output directory: {self.output_dir}")
            print(f"📊 Results saved to: {results_file}")
            print(f"📈 Overall quality score: {analysis_result.overall_score:.1f}%")
            
            return summary
            
        except Exception as e:
            error_msg = f"Error during acceptance test generation: {str(e)}"
            print(f"❌ {error_msg}")
            
            # Save error information
            error_file = self.output_dir / "error_log.json"
            with open(error_file, 'w', encoding='utf-8') as f:
                json.dump({
                    'error': error_msg,
                    'project_path': project_path,
                    'timestamp': analysis_result.timestamp if 'analysis_result' in locals() else None
                }, f, indent=2)
            
            raise
    
    def run_web_interface(self, host: str = "localhost", port: int = 5000):
        """Run the web interface for interactive usage"""
        print(f"🌐 Starting web interface at http://{host}:{port}")
        try:
            self.web_interface.run(debug=False)
        except KeyboardInterrupt:
            print("\n🛑 Web interface stopped by user")
        except Exception as e:
            print(f"❌ Failed to start web interface: {e}")
            raise
    
    def analyze_project_cli(self, project_path: str, output_dir: str = None,
                           max_cycles: int = 3, web_mode: bool = False) -> Dict:
        """CLI interface for project analysis"""
        
        if output_dir:
            self.output_dir = Path(output_dir)
            self.output_dir.mkdir(exist_ok=True)
        
        if web_mode:
            self.run_web_interface()
        else:
            return self.generate_complete_tests(project_path, max_cycles)


def main():
    """Main CLI entry point"""
    parser = argparse.ArgumentParser(
        description="Comprehensive AI-Powered Acceptance Test Generator for Spring Boot applications",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Generate complete acceptance tests
  python main.py /path/to/spring-project --output ./test-output
  
  # Run with iterative improvement cycles
  python main.py /path/to/spring-project --max-cycles 5
  
  # Start web interface
  python main.py --web --port 8080
  
  # Start dependency analysis & mock framework UI
  python main.py --mock-ui --port 8080
  
  # Analyze complex project with detailed output
  python main.py /path/to/complex-spring-project --output ./complex-tests --max-cycles 5

Environment Variables:
  OPENAI_API_KEY: Your OpenAI API key (required)
        """
    )
    
    # Main arguments
    parser.add_argument('project_path', nargs='?', 
                       help='Path to Spring Boot project directory')
    parser.add_argument('--output', '-o', 
                       default='./acceptance-tests-output',
                       help='Output directory for generated tests (default: ./acceptance-tests-output)')
    parser.add_argument('--max-cycles', '-c', type=int, default=3,
                       help='Maximum improvement cycles (default: 3)')
    
    # Mode selection
    parser.add_argument('--web', action='store_true',
                       help='Start web interface instead of CLI mode')
    parser.add_argument('--mock-ui', action='store_true',
                       help='Start dependency analysis and mock framework UI')
    parser.add_argument('--port', type=int, default=5000,
                       help='Web interface port (default: 5000)')
    parser.add_argument('--host', default='localhost',
                       help='Web interface host (default: localhost)')
    
    # Utility arguments
    parser.add_argument('--version', action='version', version='%(prog)s 1.0.0')
    parser.add_argument('--verbose', '-v', action='store_true',
                       help='Enable verbose output')
    
    args = parser.parse_args()
    
    # Check for OpenAI API key
    openai_key = os.getenv('OPENAI_API_KEY')
    if not openai_key:
        print("❌ Error: OPENAI_API_KEY environment variable is required")
        print("Please set your OpenAI API key:")
        print("export OPENAI_API_KEY='your-api-key-here'")
        sys.exit(1)
    
    # Validate arguments
    if not args.web and not args.mock_ui and not args.project_path:
        print("❌ Error: project_path is required when not using --web or --mock-ui mode")
        parser.print_help()
        sys.exit(1)
    
    if args.project_path and not Path(args.project_path).exists():
        print(f"❌ Error: Project path does not exist: {args.project_path}")
        sys.exit(1)
    
    try:
        # Initialize the generator
        generator = AcceptanceTestGenerator(openai_key, args.output)
        
        if args.web:
            # Web interface mode
            print("🌐 Starting web interface mode...")
            generator.web_interface.host = args.host
            generator.web_interface.port = args.port
            generator.run_web_interface(args.host, args.port)
        elif args.mock_ui:
            # Mock framework UI mode
            print("🎭 Starting dependency analysis & mock framework UI...")
            generator.mock_framework_ui.run(host=args.host, port=args.port, debug=args.verbose)
        else:
            # CLI mode
            print("🖥️ Starting CLI mode...")
            result = generator.analyze_project_cli(
                args.project_path, 
                args.output, 
                args.max_cycles
            )
            
            print("\n✅ Analysis completed successfully!")
            print(f"📊 Overall Score: {result['analysis']['overall_score']:.1f}%")
            print(f"📁 Output: {result['output_directory']}")
            
    except KeyboardInterrupt:
        print("\n🛑 Operation cancelled by user")
        sys.exit(0)
    except Exception as e:
        print(f"❌ Fatal error: {e}")
        if args.verbose:
            import traceback
            traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()