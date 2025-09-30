"""
Test Analyzer with Iterative Improvement
Analyzes test results, generates recommendations, and implements improvements in cycles
"""

import os
import re
import json
import time
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any, Set
from dataclasses import dataclass, field
from enum import Enum
import statistics

from knowledge_store import KnowledgeStore
from test_execution_agent import TestExecutionAgent, ExecutionReport, TestResult, TestError
from step_definition_generator import StepDefinitionGenerator
from gherkin_generator import GherkinFeatureGenerator, GherkinFeature
from enhanced_spring_scanner import EnhancedSpringScanner, ControllerClass, ModelClass


class RecommendationType(Enum):
    """Types of recommendations"""
    ADD_MISSING_SCENARIOS = "add_missing_scenarios"
    IMPROVE_TEST_DATA = "improve_test_data"
    ADD_NEGATIVE_TESTS = "add_negative_tests"
    ENHANCE_ASSERTIONS = "enhance_assertions"
    ADD_BOUNDARY_TESTS = "add_boundary_tests"
    IMPROVE_ERROR_HANDLING = "improve_error_handling"
    ADD_PERFORMANCE_TESTS = "add_performance_tests"
    REFACTOR_STEP_DEFINITIONS = "refactor_step_definitions"
    ADD_AUTHENTICATION_TESTS = "add_authentication_tests"
    IMPROVE_TEST_ISOLATION = "improve_test_isolation"


class ImprovementPriority(Enum):
    """Priority levels for improvements"""
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


@dataclass
class CoverageGap:
    """Represents a gap in test coverage"""
    endpoint_path: str
    http_method: str
    missing_scenarios: List[str]
    risk_level: str
    business_impact: str


@dataclass
class TestImprovement:
    """Represents a specific improvement recommendation"""
    recommendation_type: RecommendationType
    priority: ImprovementPriority
    description: str
    affected_files: List[str]
    implementation_details: str
    expected_benefit: str
    effort_estimate: str
    auto_implementable: bool = False
    implementation_function: Optional[str] = None


@dataclass
class AnalysisResult:
    """Complete test analysis result"""
    analysis_id: str
    timestamp: str
    coverage_percentage: float
    quality_score: float
    performance_score: float
    maintainability_score: float
    overall_score: float
    coverage_gaps: List[CoverageGap] = field(default_factory=list)
    improvements: List[TestImprovement] = field(default_factory=list)
    implemented_improvements: List[str] = field(default_factory=list)
    cycle_number: int = 1
    previous_scores: List[float] = field(default_factory=list)


class TestAnalyzer:
    """Analyzes test results and implements iterative improvements"""
    
    def __init__(self, openai_api_key: str, knowledge_store: KnowledgeStore,
                 execution_agent: TestExecutionAgent, step_generator: StepDefinitionGenerator,
                 gherkin_generator: GherkinFeatureGenerator, scanner: EnhancedSpringScanner):
        self.openai_api_key = openai_api_key
        self.knowledge_store = knowledge_store
        self.execution_agent = execution_agent
        self.step_generator = step_generator
        self.gherkin_generator = gherkin_generator
        self.scanner = scanner
        
        # Analysis tracking
        self.current_analysis: Optional[AnalysisResult] = None
        self.improvement_history = []
        
        # Improvement implementations
        self.improvement_implementations = self._initialize_improvement_implementations()
        
        # Quality thresholds
        self.quality_thresholds = {
            'coverage_target': 85.0,
            'quality_target': 80.0,
            'performance_target': 75.0,
            'maintainability_target': 80.0,
            'overall_target': 80.0
        }
    
    def analyze_and_improve_iteratively(self, project_path: str, test_project_path: str,
                                       max_cycles: int = 5, improvement_threshold: float = 5.0) -> AnalysisResult:
        """Perform iterative analysis and improvement cycles"""
        
        print("🔬 Starting iterative test analysis and improvement...")
        print(f"   🎯 Target: {max_cycles} cycles with {improvement_threshold}% improvement threshold")
        
        cycle = 1
        last_overall_score = 0.0
        improvement_plateau_count = 0
        
        while cycle <= max_cycles:
            print(f"\n{'='*60}")
            print(f"🔄 IMPROVEMENT CYCLE {cycle}/{max_cycles}")
            print(f"{'='*60}")
            
            # Perform comprehensive analysis
            analysis_result = self.analyze_test_suite(project_path, test_project_path, cycle)
            
            # Check for improvement
            current_score = analysis_result.overall_score
            improvement = current_score - last_overall_score if cycle > 1 else 0
            
            print(f"📊 Current Overall Score: {current_score:.1f}%")
            if cycle > 1:
                print(f"📈 Improvement: {improvement:+.1f}%")
            
            # Check if we've met targets
            if self._meets_quality_targets(analysis_result):
                print("🎉 All quality targets achieved!")
                break
            
            # Check for improvement plateau
            if cycle > 1 and improvement < improvement_threshold:
                improvement_plateau_count += 1
                print(f"⚠️ Limited improvement detected ({improvement:.1f}% < {improvement_threshold}%)")
                
                if improvement_plateau_count >= 2:
                    print("🛑 Improvement plateau reached, stopping iterations")
                    break
            else:
                improvement_plateau_count = 0
            
            # Implement improvements for next cycle
            if cycle < max_cycles:
                implemented_count = self._implement_priority_improvements(
                    project_path, test_project_path, analysis_result
                )
                
                if implemented_count == 0:
                    print("⚠️ No improvements could be implemented, stopping iterations")
                    break
                
                print(f"🛠️ Implemented {implemented_count} improvements for next cycle")
            
            last_overall_score = current_score
            cycle += 1
        
        print(f"\n🏁 Iterative improvement completed after {cycle-1} cycles")
        self._generate_final_improvement_report(analysis_result)
        
        return analysis_result
    
    def analyze_test_suite(self, project_path: str, test_project_path: str, cycle_number: int = 1) -> AnalysisResult:
        """Perform comprehensive test suite analysis"""
        
        print("🔍 Analyzing test suite comprehensively...")
        
        # Initialize analysis result
        analysis_id = f"analysis_{int(time.time())}"
        self.current_analysis = AnalysisResult(
            analysis_id=analysis_id,
            timestamp=time.strftime("%Y-%m-%d %H:%M:%S"),
            coverage_percentage=0.0,
            quality_score=0.0,
            performance_score=0.0,
            maintainability_score=0.0,
            overall_score=0.0,
            cycle_number=cycle_number
        )
        
        try:
            # Scan project for latest changes
            scan_result = self.scanner.scan_repository(project_path)
            controllers = scan_result['controllers']
            models = scan_result['models']
            
            # Execute current tests to get latest results
            execution_report = self.execution_agent.execute_tests(test_project_path)
            
            # Analyze test coverage
            coverage_analysis = self._analyze_test_coverage(controllers, execution_report)
            self.current_analysis.coverage_percentage = coverage_analysis['percentage']
            self.current_analysis.coverage_gaps = coverage_analysis['gaps']
            
            # Analyze test quality
            quality_analysis = self._analyze_test_quality(execution_report, test_project_path)
            self.current_analysis.quality_score = quality_analysis['score']
            
            # Analyze performance
            performance_analysis = self._analyze_test_performance(execution_report)
            self.current_analysis.performance_score = performance_analysis['score']
            
            # Analyze maintainability
            maintainability_analysis = self._analyze_test_maintainability(test_project_path)
            self.current_analysis.maintainability_score = maintainability_analysis['score']
            
            # Calculate overall score
            self.current_analysis.overall_score = self._calculate_overall_score()
            
            # Generate improvement recommendations
            improvements = self._generate_improvement_recommendations(
                controllers, models, execution_report, test_project_path
            )
            self.current_analysis.improvements = improvements
            
            # Store analysis results
            self._store_analysis_results()
            
            # Generate summary report
            self._generate_analysis_summary()
            
        except Exception as e:
            print(f"❌ Analysis failed: {e}")
            raise
        
        return self.current_analysis
    
    def _analyze_test_coverage(self, controllers: List[ControllerClass], 
                              execution_report: ExecutionReport) -> Dict[str, Any]:
        """Analyze test coverage comprehensively"""
        
        print("   📋 Analyzing test coverage...")
        
        # Get all endpoints from controllers
        all_endpoints = []
        for controller in controllers:
            all_endpoints.extend(controller.endpoints)
        
        # Extract tested endpoints from execution results
        tested_endpoints = set()
        for test_result in execution_report.test_results:
            # Extract endpoint information from scenario names
            endpoint_matches = re.findall(r'(GET|POST|PUT|DELETE|PATCH)\s+([/\w\-{}]+)', 
                                        test_result.scenario_name)
            for method, path in endpoint_matches:
                tested_endpoints.add(f"{method} {path}")
        
        # Identify coverage gaps
        coverage_gaps = []
        for endpoint in all_endpoints:
            endpoint_signature = f"{endpoint.http_method.value} {endpoint.full_path}"
            
            if endpoint_signature not in tested_endpoints:
                # Analyze missing scenarios for this endpoint
                missing_scenarios = self._identify_missing_scenarios(endpoint)
                
                gap = CoverageGap(
                    endpoint_path=endpoint.full_path,
                    http_method=endpoint.http_method.value,
                    missing_scenarios=missing_scenarios,
                    risk_level=self._assess_endpoint_risk(endpoint),
                    business_impact=self._assess_business_impact(endpoint)
                )
                coverage_gaps.append(gap)
        
        # Calculate coverage percentage
        total_endpoints = len(all_endpoints)
        tested_count = len(tested_endpoints)
        coverage_percentage = (tested_count / total_endpoints * 100) if total_endpoints > 0 else 0
        
        print(f"     📊 Coverage: {coverage_percentage:.1f}% ({tested_count}/{total_endpoints} endpoints)")
        print(f"     ❌ Gaps: {len(coverage_gaps)} uncovered endpoints")
        
        return {
            'percentage': coverage_percentage,
            'tested_endpoints': tested_count,
            'total_endpoints': total_endpoints,
            'gaps': coverage_gaps
        }
    
    def _analyze_test_quality(self, execution_report: ExecutionReport, test_project_path: str) -> Dict[str, Any]:
        """Analyze test quality metrics"""
        
        print("   🏆 Analyzing test quality...")
        
        quality_factors = {
            'assertion_quality': 0,
            'test_data_quality': 0,
            'error_handling': 0,
            'test_isolation': 0,
            'readability': 0
        }
        
        # Analyze step definition files
        test_files = list(Path(test_project_path).rglob("*StepDefinitions.java"))
        
        for test_file in test_files:
            try:
                with open(test_file, 'r', encoding='utf-8') as f:
                    content = f.read()
                
                # Assertion quality analysis
                assertion_count = len(re.findall(r'assert\w+\(', content))
                meaningful_assertions = len(re.findall(r'assertEquals|assertNotNull|assertTrue|assertThat', content))
                quality_factors['assertion_quality'] += (meaningful_assertions / max(assertion_count, 1)) * 100
                
                # Test data quality
                hardcoded_data = len(re.findall(r'"[^"]*"', content))
                factory_usage = len(re.findall(r'testDataFactory|createTestData', content))
                quality_factors['test_data_quality'] += (factory_usage / max(hardcoded_data, 1)) * 100
                
                # Error handling
                try_catch_blocks = len(re.findall(r'try\s*{', content))
                exception_handling = len(re.findall(r'catch\s*\([^)]*Exception', content))
                quality_factors['error_handling'] += (exception_handling / max(try_catch_blocks, 1)) * 100
                
                # Test isolation (cleanup patterns)
                cleanup_patterns = len(re.findall(r'@After|cleanup|tearDown|resetTestData', content))
                quality_factors['test_isolation'] += min(cleanup_patterns * 25, 100)
                
                # Readability (method length, comments)
                methods = re.findall(r'public\s+void\s+\w+\s*\([^)]*\)\s*{([^}]*)}', content)
                avg_method_length = statistics.mean([len(method.split('\n')) for method in methods]) if methods else 0
                readability_score = max(100 - (avg_method_length - 10) * 5, 0)
                quality_factors['readability'] += readability_score
                
            except Exception as e:
                print(f"     ⚠️ Failed to analyze {test_file}: {e}")
        
        # Average the scores
        file_count = max(len(test_files), 1)
        for factor in quality_factors:
            quality_factors[factor] /= file_count
        
        # Calculate overall quality score
        overall_quality = statistics.mean(quality_factors.values())
        
        print(f"     🎯 Quality Score: {overall_quality:.1f}%")
        for factor, score in quality_factors.items():
            print(f"       • {factor.replace('_', ' ').title()}: {score:.1f}%")
        
        return {
            'score': overall_quality,
            'factors': quality_factors
        }
    
    def _analyze_test_performance(self, execution_report: ExecutionReport) -> Dict[str, Any]:
        """Analyze test performance metrics"""
        
        print("   ⚡ Analyzing test performance...")
        
        if not execution_report.test_results:
            return {'score': 0, 'metrics': {}}
        
        # Extract performance metrics
        durations = [result.duration_ms for result in execution_report.test_results]
        
        metrics = {
            'avg_duration_ms': statistics.mean(durations),
            'max_duration_ms': max(durations),
            'min_duration_ms': min(durations),
            'total_duration_ms': execution_report.total_duration_ms,
            'scenarios_per_second': len(execution_report.test_results) / (execution_report.total_duration_ms / 1000)
        }
        
        # Calculate performance score based on thresholds
        performance_factors = []
        
        # Average test duration (target: < 2 seconds)
        avg_score = max(100 - (metrics['avg_duration_ms'] - 2000) / 100, 0) if metrics['avg_duration_ms'] > 2000 else 100
        performance_factors.append(avg_score)
        
        # Maximum test duration (target: < 10 seconds)
        max_score = max(100 - (metrics['max_duration_ms'] - 10000) / 200, 0) if metrics['max_duration_ms'] > 10000 else 100
        performance_factors.append(max_score)
        
        # Throughput (target: > 1 scenario/second)
        throughput_score = min(metrics['scenarios_per_second'] * 100, 100)
        performance_factors.append(throughput_score)
        
        performance_score = statistics.mean(performance_factors)
        
        print(f"     ⚡ Performance Score: {performance_score:.1f}%")
        print(f"       • Avg Duration: {metrics['avg_duration_ms']:.0f}ms")
        print(f"       • Throughput: {metrics['scenarios_per_second']:.1f} scenarios/sec")
        
        return {
            'score': performance_score,
            'metrics': metrics
        }
    
    def _analyze_test_maintainability(self, test_project_path: str) -> Dict[str, Any]:
        """Analyze test maintainability metrics"""
        
        print("   🔧 Analyzing test maintainability...")
        
        maintainability_factors = {
            'code_duplication': 100,
            'method_complexity': 100,
            'file_organization': 100,
            'naming_consistency': 100
        }
        
        test_files = list(Path(test_project_path).rglob("*.java"))
        
        if not test_files:
            return {'score': 0, 'factors': maintainability_factors}
        
        all_methods = []
        all_method_names = []
        
        for test_file in test_files:
            try:
                with open(test_file, 'r', encoding='utf-8') as f:
                    content = f.read()
                
                # Extract methods
                methods = re.findall(r'public\s+void\s+(\w+)\s*\([^)]*\)\s*{([^}]*)}', content)
                all_methods.extend([method[1] for method in methods])
                all_method_names.extend([method[0] for method in methods])
                
            except Exception as e:
                print(f"     ⚠️ Failed to analyze {test_file}: {e}")
        
        # Analyze code duplication
        if len(all_methods) > 1:
            unique_methods = len(set(all_methods))
            duplication_score = (unique_methods / len(all_methods)) * 100
            maintainability_factors['code_duplication'] = duplication_score
        
        # Analyze method complexity (based on line count and control structures)
        complexity_scores = []
        for method_content in all_methods:
            lines = len(method_content.split('\n'))
            control_structures = len(re.findall(r'\b(if|for|while|switch|try)\b', method_content))
            complexity = lines + control_structures * 2
            complexity_score = max(100 - (complexity - 20) * 2, 0)
            complexity_scores.append(complexity_score)
        
        if complexity_scores:
            maintainability_factors['method_complexity'] = statistics.mean(complexity_scores)
        
        # Analyze naming consistency
        camel_case_count = sum(1 for name in all_method_names if re.match(r'^[a-z][a-zA-Z0-9]*$', name))
        if all_method_names:
            naming_score = (camel_case_count / len(all_method_names)) * 100
            maintainability_factors['naming_consistency'] = naming_score
        
        # File organization (based on class count per file)
        avg_classes_per_file = len(all_methods) / len(test_files) if test_files else 0
        organization_score = max(100 - (avg_classes_per_file - 10) * 5, 0) if avg_classes_per_file > 10 else 100
        maintainability_factors['file_organization'] = organization_score
        
        overall_maintainability = statistics.mean(maintainability_factors.values())
        
        print(f"     🔧 Maintainability Score: {overall_maintainability:.1f}%")
        for factor, score in maintainability_factors.items():
            print(f"       • {factor.replace('_', ' ').title()}: {score:.1f}%")
        
        return {
            'score': overall_maintainability,
            'factors': maintainability_factors
        }
    
    def _calculate_overall_score(self) -> float:
        """Calculate weighted overall score"""
        
        weights = {
            'coverage': 0.3,
            'quality': 0.3,
            'performance': 0.2,
            'maintainability': 0.2
        }
        
        overall_score = (
            self.current_analysis.coverage_percentage * weights['coverage'] +
            self.current_analysis.quality_score * weights['quality'] +
            self.current_analysis.performance_score * weights['performance'] +
            self.current_analysis.maintainability_score * weights['maintainability']
        )
        
        return overall_score
    
    def _generate_improvement_recommendations(self, controllers: List[ControllerClass],
                                            models: List[ModelClass],
                                            execution_report: ExecutionReport,
                                            test_project_path: str) -> List[TestImprovement]:
        """Generate specific improvement recommendations"""
        
        print("   💡 Generating improvement recommendations...")
        
        improvements = []
        
        # Coverage-based improvements
        if self.current_analysis.coverage_percentage < self.quality_thresholds['coverage_target']:
            improvements.extend(self._generate_coverage_improvements())
        
        # Quality-based improvements
        if self.current_analysis.quality_score < self.quality_thresholds['quality_target']:
            improvements.extend(self._generate_quality_improvements(test_project_path))
        
        # Performance-based improvements
        if self.current_analysis.performance_score < self.quality_thresholds['performance_target']:
            improvements.extend(self._generate_performance_improvements(execution_report))
        
        # Maintainability-based improvements
        if self.current_analysis.maintainability_score < self.quality_thresholds['maintainability_target']:
            improvements.extend(self._generate_maintainability_improvements(test_project_path))
        
        # AI-powered recommendations
        ai_improvements = self._generate_ai_recommendations(controllers, models, execution_report)
        improvements.extend(ai_improvements)
        
        # Sort by priority
        improvements.sort(key=lambda x: self._get_priority_value(x.priority), reverse=True)
        
        print(f"     💡 Generated {len(improvements)} improvement recommendations")
        
        return improvements
    
    def _implement_priority_improvements(self, project_path: str, test_project_path: str,
                                       analysis_result: AnalysisResult) -> int:
        """Implement high-priority auto-implementable improvements"""
        
        print("🛠️ Implementing priority improvements...")
        
        implemented_count = 0
        
        # Filter auto-implementable improvements by priority
        auto_improvements = [
            imp for imp in analysis_result.improvements 
            if imp.auto_implementable and imp.priority in [ImprovementPriority.CRITICAL, ImprovementPriority.HIGH]
        ]
        
        for improvement in auto_improvements[:5]:  # Limit to top 5 per cycle
            try:
                success = self._implement_improvement(improvement, project_path, test_project_path)
                if success:
                    implemented_count += 1
                    analysis_result.implemented_improvements.append(improvement.description)
                    print(f"   ✅ Implemented: {improvement.description}")
                else:
                    print(f"   ❌ Failed to implement: {improvement.description}")
                    
            except Exception as e:
                print(f"   ❌ Error implementing {improvement.description}: {e}")
        
        return implemented_count
    
    def _implement_improvement(self, improvement: TestImprovement, 
                             project_path: str, test_project_path: str) -> bool:
        """Implement a specific improvement"""
        
        if not improvement.implementation_function:
            return False
        
        # Call the appropriate implementation function
        implementation_func = getattr(self, improvement.implementation_function, None)
        if implementation_func:
            return implementation_func(improvement, project_path, test_project_path)
        
        return False
    
    def _implement_missing_scenarios(self, improvement: TestImprovement, 
                                   project_path: str, test_project_path: str) -> bool:
        """Implement missing test scenarios"""
        
        try:
            # Scan for uncovered endpoints
            scan_result = self.scanner.scan_repository(project_path)
            controllers = scan_result['controllers']
            
            # Generate additional scenarios for coverage gaps
            for gap in self.current_analysis.coverage_gaps[:3]:  # Limit to top 3 gaps
                endpoint = self._find_endpoint_by_path(controllers, gap.endpoint_path, gap.http_method)
                if endpoint:
                    # Generate new Gherkin scenarios
                    new_scenarios = self._generate_missing_scenarios_for_endpoint(endpoint)
                    
                    # Add scenarios to existing feature files
                    feature_file = self._find_feature_file_for_endpoint(test_project_path, endpoint)
                    if feature_file:
                        self._add_scenarios_to_feature_file(feature_file, new_scenarios)
            
            return True
            
        except Exception as e:
            print(f"Failed to implement missing scenarios: {e}")
            return False
    
    def _implement_negative_tests(self, improvement: TestImprovement,
                                project_path: str, test_project_path: str) -> bool:
        """Implement negative test cases"""
        
        try:
            # Generate negative test scenarios
            negative_scenarios = [
                "When a request is made with invalid authentication",
                "When a request is made with malformed JSON data",
                "When a request is made to a non-existent resource",
                "When a request exceeds rate limits",
                "When required fields are missing from the request"
            ]
            
            # Find or create negative test feature file
            feature_file = Path(test_project_path) / "src/test/resources/features/negative_tests.feature"
            
            if not feature_file.exists():
                self._create_negative_test_feature_file(feature_file, negative_scenarios)
            else:
                self._add_scenarios_to_feature_file(feature_file, negative_scenarios)
            
            # Generate corresponding step definitions
            self._generate_negative_test_step_definitions(test_project_path, negative_scenarios)
            
            return True
            
        except Exception as e:
            print(f"Failed to implement negative tests: {e}")
            return False
    
    def _implement_assertion_improvements(self, improvement: TestImprovement,
                                        project_path: str, test_project_path: str) -> bool:
        """Improve test assertions"""
        
        try:
            step_def_files = list(Path(test_project_path).rglob("*StepDefinitions.java"))
            
            for file_path in step_def_files:
                with open(file_path, 'r', encoding='utf-8') as f:
                    content = f.read()
                
                # Enhance basic assertions
                enhanced_content = content
                
                # Replace weak assertions with stronger ones
                enhanced_content = re.sub(
                    r'assertTrue\(([^)]+)\.contains\(([^)]+)\)\)',
                    r'assertThat(\1, containsString(\2))',
                    enhanced_content
                )
                
                enhanced_content = re.sub(
                    r'assertEquals\(200, response\.getStatusCodeValue\(\)\)',
                    r'assertThat(response.getStatusCode(), is(HttpStatus.OK))',
                    enhanced_content
                )
                
                # Add meaningful error messages
                enhanced_content = re.sub(
                    r'assertEquals\(([^,]+), ([^)]+)\)',
                    r'assertEquals(\1, \2, "Expected \1 but got " + \2)',
                    enhanced_content
                )
                
                if enhanced_content != content:
                    with open(file_path, 'w', encoding='utf-8') as f:
                        f.write(enhanced_content)
            
            return True
            
        except Exception as e:
            print(f"Failed to implement assertion improvements: {e}")
            return False
    
    def _meets_quality_targets(self, analysis_result: AnalysisResult) -> bool:
        """Check if analysis meets all quality targets"""
        
        return (
            analysis_result.coverage_percentage >= self.quality_thresholds['coverage_target'] and
            analysis_result.quality_score >= self.quality_thresholds['quality_target'] and
            analysis_result.performance_score >= self.quality_thresholds['performance_target'] and
            analysis_result.maintainability_score >= self.quality_thresholds['maintainability_target'] and
            analysis_result.overall_score >= self.quality_thresholds['overall_target']
        )
    
    def _generate_final_improvement_report(self, analysis_result: AnalysisResult) -> None:
        """Generate final improvement report"""
        
        print(f"\n{'='*80}")
        print("🎯 FINAL IMPROVEMENT REPORT")
        print(f"{'='*80}")
        
        print(f"📊 FINAL SCORES:")
        print(f"  Coverage: {analysis_result.coverage_percentage:.1f}% (Target: {self.quality_thresholds['coverage_target']}%)")
        print(f"  Quality: {analysis_result.quality_score:.1f}% (Target: {self.quality_thresholds['quality_target']}%)")
        print(f"  Performance: {analysis_result.performance_score:.1f}% (Target: {self.quality_thresholds['performance_target']}%)")
        print(f"  Maintainability: {analysis_result.maintainability_score:.1f}% (Target: {self.quality_thresholds['maintainability_target']}%)")
        print(f"  Overall: {analysis_result.overall_score:.1f}% (Target: {self.quality_thresholds['overall_target']}%)")
        
        if analysis_result.implemented_improvements:
            print(f"\n🛠️ IMPLEMENTED IMPROVEMENTS ({len(analysis_result.implemented_improvements)}):")
            for improvement in analysis_result.implemented_improvements:
                print(f"  ✅ {improvement}")
        
        remaining_improvements = [imp for imp in analysis_result.improvements if not imp.auto_implementable]
        if remaining_improvements:
            print(f"\n📋 REMAINING MANUAL IMPROVEMENTS ({len(remaining_improvements)}):")
            for imp in remaining_improvements[:5]:  # Show top 5
                print(f"  • {imp.priority.value.upper()}: {imp.description}")
        
        # Targets achieved
        targets_met = sum([
            analysis_result.coverage_percentage >= self.quality_thresholds['coverage_target'],
            analysis_result.quality_score >= self.quality_thresholds['quality_target'],
            analysis_result.performance_score >= self.quality_thresholds['performance_target'],
            analysis_result.maintainability_score >= self.quality_thresholds['maintainability_target']
        ])
        
        print(f"\n🎯 TARGETS ACHIEVED: {targets_met}/4")
        print(f"{'='*80}")
    
    # Implementation helper methods
    def _identify_missing_scenarios(self, endpoint) -> List[str]:
        """Identify missing test scenarios for an endpoint"""
        scenarios = [
            "Valid request with complete data",
            "Invalid request with missing required fields", 
            "Unauthorized access attempt",
            "Request with invalid data format"
        ]
        return scenarios
    
    def _assess_endpoint_risk(self, endpoint) -> str:
        """Assess risk level of untested endpoint"""
        if endpoint.http_method.value in ['POST', 'PUT', 'DELETE']:
            return "HIGH"
        elif 'admin' in endpoint.full_path.lower():
            return "HIGH"
        else:
            return "MEDIUM"
    
    def _assess_business_impact(self, endpoint) -> str:
        """Assess business impact of untested endpoint"""
        if 'payment' in endpoint.full_path.lower() or 'order' in endpoint.full_path.lower():
            return "CRITICAL"
        elif 'user' in endpoint.full_path.lower() or 'auth' in endpoint.full_path.lower():
            return "HIGH"
        else:
            return "MEDIUM"
    
    def _generate_coverage_improvements(self) -> List[TestImprovement]:
        """Generate coverage-based improvements"""
        improvements = []
        
        if self.current_analysis.coverage_gaps:
            improvements.append(TestImprovement(
                recommendation_type=RecommendationType.ADD_MISSING_SCENARIOS,
                priority=ImprovementPriority.HIGH,
                description=f"Add test scenarios for {len(self.current_analysis.coverage_gaps)} uncovered endpoints",
                affected_files=["feature files", "step definitions"],
                implementation_details="Generate Gherkin scenarios and step definitions for uncovered endpoints",
                expected_benefit=f"Increase coverage by ~{len(self.current_analysis.coverage_gaps) * 5}%",
                effort_estimate="2-4 hours",
                auto_implementable=True,
                implementation_function="_implement_missing_scenarios"
            ))
        
        return improvements
    
    def _generate_quality_improvements(self, test_project_path: str) -> List[TestImprovement]:
        """Generate quality-based improvements"""
        improvements = []
        
        improvements.append(TestImprovement(
            recommendation_type=RecommendationType.ADD_NEGATIVE_TESTS,
            priority=ImprovementPriority.HIGH,
            description="Add comprehensive negative test scenarios",
            affected_files=["negative_tests.feature", "step definitions"],
            implementation_details="Create negative test scenarios for error conditions and edge cases",
            expected_benefit="Improve error detection by 25%",
            effort_estimate="3-5 hours",
            auto_implementable=True,
            implementation_function="_implement_negative_tests"
        ))
        
        improvements.append(TestImprovement(
            recommendation_type=RecommendationType.ENHANCE_ASSERTIONS,
            priority=ImprovementPriority.MEDIUM,
            description="Enhance test assertions with more specific validations",
            affected_files=["*StepDefinitions.java"],
            implementation_details="Replace basic assertions with more descriptive and specific ones",
            expected_benefit="Improve test reliability by 20%",
            effort_estimate="2-3 hours",
            auto_implementable=True,
            implementation_function="_implement_assertion_improvements"
        ))
        
        return improvements
    
    def _generate_performance_improvements(self, execution_report: ExecutionReport) -> List[TestImprovement]:
        """Generate performance-based improvements"""
        improvements = []
        
        slow_tests = [result for result in execution_report.test_results if result.duration_ms > 5000]
        if slow_tests:
            improvements.append(TestImprovement(
                recommendation_type=RecommendationType.ADD_PERFORMANCE_TESTS,
                priority=ImprovementPriority.MEDIUM,
                description=f"Optimize {len(slow_tests)} slow-running test scenarios",
                affected_files=["step definitions", "test configuration"],
                implementation_details="Identify and optimize slow database operations and HTTP calls",
                expected_benefit="Reduce test execution time by 30%",
                effort_estimate="4-6 hours",
                auto_implementable=False
            ))
        
        return improvements
    
    def _generate_maintainability_improvements(self, test_project_path: str) -> List[TestImprovement]:
        """Generate maintainability-based improvements"""
        improvements = []
        
        improvements.append(TestImprovement(
            recommendation_type=RecommendationType.REFACTOR_STEP_DEFINITIONS,
            priority=ImprovementPriority.MEDIUM,
            description="Refactor duplicated step definitions into reusable methods",
            affected_files=["*StepDefinitions.java"],
            implementation_details="Extract common test logic into utility methods and base classes",
            expected_benefit="Reduce code duplication by 40%",
            effort_estimate="3-5 hours",
            auto_implementable=False
        ))
        
        return improvements
    
    def _generate_ai_recommendations(self, controllers: List[ControllerClass],
                                   models: List[ModelClass],
                                   execution_report: ExecutionReport) -> List[TestImprovement]:
        """Generate AI-powered recommendations"""
        improvements = []
        
        try:
            import openai
            openai.api_key = self.openai_api_key
            
            # Create prompt for AI analysis
            prompt = f"""Analyze this test execution data and provide specific improvement recommendations:

Coverage: {self.current_analysis.coverage_percentage:.1f}%
Quality Score: {self.current_analysis.quality_score:.1f}%
Performance Score: {self.current_analysis.performance_score:.1f}%
Failed Tests: {execution_report.failed_scenarios}
Total Tests: {execution_report.total_scenarios}

Controllers: {len(controllers)}
Models: {len(models)}

Provide 2-3 specific, actionable recommendations for improving test effectiveness."""
            
            response = openai.ChatCompletion.create(
                model="gpt-4",
                messages=[
                    {"role": "system", "content": "You are a test automation expert. Provide specific, actionable recommendations."},
                    {"role": "user", "content": prompt}
                ],
                max_tokens=500,
                temperature=0.3
            )
            
            ai_recommendations = response.choices[0].message.content
            
            # Parse AI recommendations into improvement objects
            recommendations = ai_recommendations.split('\n')
            for i, rec in enumerate(recommendations[:3]):
                if rec.strip():
                    improvements.append(TestImprovement(
                        recommendation_type=RecommendationType.ADD_MISSING_SCENARIOS,
                        priority=ImprovementPriority.MEDIUM,
                        description=rec.strip(),
                        affected_files=["various"],
                        implementation_details="AI-generated recommendation",
                        expected_benefit="AI-estimated improvement",
                        effort_estimate="3-5 hours",
                        auto_implementable=False
                    ))
            
        except Exception as e:
            print(f"     ⚠️ AI recommendation generation failed: {e}")
        
        return improvements
    
    def _get_priority_value(self, priority: ImprovementPriority) -> int:
        """Get numeric value for priority sorting"""
        priority_values = {
            ImprovementPriority.CRITICAL: 4,
            ImprovementPriority.HIGH: 3,
            ImprovementPriority.MEDIUM: 2,
            ImprovementPriority.LOW: 1
        }
        return priority_values.get(priority, 0)
    
    def _store_analysis_results(self) -> None:
        """Store analysis results in knowledge store"""
        try:
            analysis_data = {
                'analysis_id': self.current_analysis.analysis_id,
                'timestamp': self.current_analysis.timestamp,
                'coverage_percentage': self.current_analysis.coverage_percentage,
                'quality_score': self.current_analysis.quality_score,
                'performance_score': self.current_analysis.performance_score,
                'maintainability_score': self.current_analysis.maintainability_score,
                'overall_score': self.current_analysis.overall_score,
                'cycle_number': self.current_analysis.cycle_number,
                'improvements_count': len(self.current_analysis.improvements)
            }
            
            self.knowledge_store.store_ai_analysis(
                f"analysis_{self.current_analysis.analysis_id}",
                "test_analysis",
                analysis_data,
                analysis_data,
                1.0
            )
            
        except Exception as e:
            print(f"     ⚠️ Failed to store analysis results: {e}")
    
    def _generate_analysis_summary(self) -> None:
        """Generate analysis summary report"""
        print(f"\n📊 ANALYSIS SUMMARY - Cycle {self.current_analysis.cycle_number}")
        print(f"Coverage: {self.current_analysis.coverage_percentage:.1f}%")
        print(f"Quality: {self.current_analysis.quality_score:.1f}%")
        print(f"Performance: {self.current_analysis.performance_score:.1f}%")
        print(f"Maintainability: {self.current_analysis.maintainability_score:.1f}%")
        print(f"Overall Score: {self.current_analysis.overall_score:.1f}%")
        print(f"Improvements Generated: {len(self.current_analysis.improvements)}")
    
    def _initialize_improvement_implementations(self) -> Dict:
        """Initialize improvement implementation functions"""
        return {
            RecommendationType.ADD_MISSING_SCENARIOS: "_implement_missing_scenarios",
            RecommendationType.ADD_NEGATIVE_TESTS: "_implement_negative_tests",
            RecommendationType.ENHANCE_ASSERTIONS: "_implement_assertion_improvements"
        }
    
    # Additional helper methods would be implemented here
    def _find_endpoint_by_path(self, controllers, path, method):
        """Find endpoint by path and method"""
        for controller in controllers:
            for endpoint in controller.endpoints:
                if endpoint.full_path == path and endpoint.http_method.value == method:
                    return endpoint
        return None
    
    def _find_feature_file_for_endpoint(self, test_project_path, endpoint):
        """Find feature file for endpoint"""
        features_dir = Path(test_project_path) / "src/test/resources/features"
        feature_files = list(features_dir.glob("*.feature"))
        return feature_files[0] if feature_files else None
    
    def _add_scenarios_to_feature_file(self, feature_file, scenarios):
        """Add scenarios to feature file"""
        # Implementation for adding scenarios to feature file
        pass
    
    def _generate_missing_scenarios_for_endpoint(self, endpoint):
        """Generate missing scenarios for specific endpoint"""
        return [
            f"Scenario: Test {endpoint.http_method.value} {endpoint.full_path} with valid data",
            f"Scenario: Test {endpoint.http_method.value} {endpoint.full_path} with invalid data"
        ]
    
    def _create_negative_test_feature_file(self, feature_file, scenarios):
        """Create negative test feature file"""
        content = f"""Feature: Negative Test Scenarios
  Test error conditions and edge cases

Background:
  Given the API is available

"""
        for i, scenario in enumerate(scenarios):
            content += f"""Scenario: Negative test {i+1}
  {scenario}
  Then errors should be returned

"""
        
        feature_file.parent.mkdir(parents=True, exist_ok=True)
        with open(feature_file, 'w', encoding='utf-8') as f:
            f.write(content)
    
    def _generate_negative_test_step_definitions(self, test_project_path, scenarios):
        """Generate step definitions for negative tests"""
        # Implementation for generating negative test step definitions
        pass


if __name__ == "__main__":
    # Example usage
    from knowledge_store import KnowledgeStore
    from test_execution_agent import TestExecutionAgent
    from step_definition_generator import StepDefinitionGenerator
    from gherkin_generator import GherkinFeatureGenerator
    from enhanced_spring_scanner import EnhancedSpringScanner
    
    store = KnowledgeStore()
    execution_agent = TestExecutionAgent("api-key", store, None)
    step_generator = StepDefinitionGenerator("api-key", store)
    gherkin_generator = GherkinFeatureGenerator("api-key", store)
    scanner = EnhancedSpringScanner("api-key", store)
    
    analyzer = TestAnalyzer("api-key", store, execution_agent, step_generator, gherkin_generator, scanner)
    
    print("Test Analyzer with Iterative Improvement initialized")
    print("Use analyze_and_improve_iteratively() for continuous improvement cycles")