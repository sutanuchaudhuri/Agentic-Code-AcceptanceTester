#!/usr/bin/env python3
"""
Example usage script for the Java Spring Project Analyzer
Demonstrates how to use the analyzer programmatically
"""

import os
from pathlib import Path
from main import SpringProjectAnalyzer


def example_usage():
    """Example of how to use the Spring Project Analyzer"""
    
    # Example project path (replace with actual path)
    project_path = "/path/to/your/spring/project"
    
    # Check if project exists
    if not Path(project_path).exists():
        print(f"❌ Project path does not exist: {project_path}")
        print("Please update the project_path variable with a valid Spring project path")
        return
    
    # Optional: Set OpenAI API key for AI explanations
    openai_api_key = os.environ.get('OPENAI_API_KEY')
    if not openai_api_key:
        print("⚠️ No OpenAI API key found. AI explanations will be skipped.")
        print("Set OPENAI_API_KEY environment variable to enable AI features.")
    
    # Initialize the analyzer
    print("🚀 Initializing Spring Project Analyzer...")
    analyzer = SpringProjectAnalyzer(openai_api_key)
    
    # Run the analysis
    print(f"🔍 Analyzing project: {project_path}")
    results = analyzer.analyze_project(
        project_path=project_path,
        output_dir="./example_analysis_output",
        create_minimal=True,  # Create minimal project subset
        explain_endpoints=True  # Generate AI explanations (if API key available)
    )
    
    # Display results
    if results['success']:
        print("\n🎉 Analysis completed successfully!")
        print(f"📊 Results saved to: {results['output_dir']}")
        
        # Display summary statistics
        stages = results.get('stages', {})
        
        java_extraction = stages.get('java_extraction', {})
        print(f"📁 Java files found: {java_extraction.get('files_found', 0)}")
        
        spring_detection = stages.get('spring_detection', {})
        if spring_detection.get('is_spring_project'):
            print(f"🍃 Spring project confirmed with {spring_detection.get('spring_annotations_count', 0)} annotations")
        
        endpoint_extraction = stages.get('endpoint_extraction', {})
        print(f"🔌 REST endpoints found: {endpoint_extraction.get('endpoint_count', 0)}")
        
        minimal_project = stages.get('minimal_project', {})
        if minimal_project:
            print(f"📦 Minimal project created with {minimal_project.get('files_copied', 0)} files")
        
        compilation = stages.get('compilation', {})
        if compilation:
            status = "✅ Success" if compilation.get('success') else "❌ Failed"
            print(f"⚙️ Compilation validation: {status}")
        
        ai_explanations = stages.get('ai_explanations', {})
        if ai_explanations:
            print(f"🤖 AI explanations generated: {ai_explanations.get('explanations_count', 0)}")
        
        print(f"\n📖 Check the analysis report at: {results['output_dir']}/analysis_summary.md")
        
    else:
        print(f"\n❌ Analysis failed: {results.get('error', 'Unknown error')}")


def analyze_specific_components():
    """Example of using individual components"""
    
    print("\n🔧 Example: Using individual components")
    
    # Example of using just the endpoint extractor
    from endpoint_extractor import SpringEndpointExtractor
    
    # Sample Java controller content
    sample_controller = {
        "UserController.java": """
        package com.example.controller;
        
        import org.springframework.web.bind.annotation.*;
        import com.example.model.User;
        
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
        }
        """
    }
    
    # Extract endpoints
    extractor = SpringEndpointExtractor()
    endpoints = extractor.extract_endpoints(sample_controller)
    
    print(f"📋 Found {len(endpoints)} endpoints:")
    for endpoint in endpoints:
        print(f"   {endpoint.http_method.value} {endpoint.full_path} -> {endpoint.method_name}")
    
    # Get summary
    summary = extractor.get_endpoint_summary(endpoints)
    print(f"📊 Summary: {summary['total_endpoints']} total endpoints")
    print(f"   By method: {summary['by_http_method']}")


if __name__ == "__main__":
    print("Java Spring Project Analyzer - Example Usage")
    print("=" * 50)
    
    # Run main example
    example_usage()
    
    # Run component example
    analyze_specific_components()
    
    print("\n" + "=" * 50)
    print("Example completed! Check the output directory for results.")
    print("For command-line usage, run: python main.py /path/to/spring/project")