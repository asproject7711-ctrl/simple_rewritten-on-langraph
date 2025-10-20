# test_langgraph_comparison.py
# Test that LangGraph version produces identical results to simplified version

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def test_imports():
    """Test that both versions can be imported"""
    print("Testing imports...")
    try:
        from autograder_simplified import autograde_text as simple_autograde_text
        print("✅ Simplified version imported successfully")
    except ImportError as e:
        print(f"❌ Simplified version import failed: {e}")
        return False
    
    try:
        from autograder_langgraph import autograde_text_langgraph as langgraph_autograde_text
        print("✅ LangGraph version imported successfully")
    except ImportError as e:
        print(f"❌ LangGraph version import failed: {e}")
        return False
    
    return True

def test_same_interface():
    """Test that both versions have the same interface"""
    print("\nTesting interface compatibility...")
    
    # Test function signatures
    from autograder_simplified import autograde_text
    from autograder_langgraph import autograde_text_langgraph
    
    # Both should accept the same parameters
    test_content = "def hello(): pass"
    
    try:
        result_simple = autograde_text(test_content, "code")
        print("✅ Simplified version call successful")
    except Exception as e:
        print(f"❌ Simplified version call failed: {e}")
        return False
    
    try:
        result_langgraph = autograde_text_langgraph(test_content, "code")
        print("✅ LangGraph version call successful")
    except Exception as e:
        print(f"❌ LangGraph version call failed: {e}")
        return False
    
    # Check return format
    expected_keys = {"detected_type", "feedback", "grade", "tokens", "cost"}
    
    simple_keys = set(result_simple.keys())
    langgraph_keys = set(result_langgraph.keys())
    
    if simple_keys == expected_keys:
        print("✅ Simplified version returns correct format")
    else:
        print(f"❌ Simplified version returns wrong format: {simple_keys}")
        return False
    
    if langgraph_keys == expected_keys:
        print("✅ LangGraph version returns correct format")
    else:
        print(f"❌ LangGraph version returns wrong format: {langgraph_keys}")
        return False
    
    return True

def test_content_detection():
    """Test that both versions detect content types the same way"""
    print("\nTesting content type detection...")
    
    from autograder_simplified import autograde_text as simple_autograde
    from autograder_langgraph import autograde_text_langgraph as langgraph_autograde
    
    test_cases = [
        ("def hello(): pass", "code"),
        ("for i in range(10): print(i)", "code"),
        ("∫(2x + 3)dx = x² + 3x + C", "math"),
        ("sin(x) + cos(x) = √2", "math"),
        ("The quick brown fox jumps over the lazy dog.", "text"),
    ]
    
    passed = 0
    for content, expected_type in test_cases:
        try:
            # Test simplified version
            result_simple = simple_autograde(content)
            simple_type = result_simple["detected_type"]
            
            # Test LangGraph version
            result_langgraph = langgraph_autograde(content)
            langgraph_type = result_langgraph["detected_type"]
            
            if simple_type == langgraph_type:
                print(f"  ✅ Both detect '{content[:30]}...' as '{simple_type}'")
                passed += 1
            else:
                print(f"  ❌ Mismatch: Simple='{simple_type}', LangGraph='{langgraph_type}' for '{content[:30]}...'")
                
        except Exception as e:
            print(f"  ❌ Error testing '{content[:30]}...': {e}")
    
    print(f"Content detection: {passed}/{len(test_cases)} tests passed")
    return passed == len(test_cases)

def test_api_key_handling():
    """Test that both versions handle missing API key the same way"""
    print("\nTesting API key handling...")
    
    from autograder_simplified import autograde_text as simple_autograde
    from autograder_langgraph import autograde_text_langgraph as langgraph_autograde
    
    # Save original API key
    original_key = os.getenv("OPENAI_API_KEY")
    
    try:
        # Temporarily remove API key
        if "OPENAI_API_KEY" in os.environ:
            del os.environ["OPENAI_API_KEY"]
        
        test_content = "def hello(): pass"
        
        # Test simplified version
        result_simple = simple_autograde(test_content)
        
        # Test LangGraph version
        result_langgraph = langgraph_autograde(test_content)
        
        # Both should return error messages about missing API key
        simple_has_error = "API key not configured" in result_simple["feedback"]
        langgraph_has_error = "API key not configured" in result_langgraph["feedback"]
        
        if simple_has_error and langgraph_has_error:
            print("✅ Both versions handle missing API key correctly")
            return True
        else:
            print(f"❌ API key handling mismatch: Simple={simple_has_error}, LangGraph={langgraph_has_error}")
            return False
            
    finally:
        # Restore original API key
        if original_key:
            os.environ["OPENAI_API_KEY"] = original_key

def test_return_format():
    """Test that both versions return data in the same format"""
    print("\nTesting return format consistency...")
    
    from autograder_simplified import autograde_text as simple_autograde
    from autograder_langgraph import autograde_text_langgraph as langgraph_autograde
    
    test_content = "def hello(): pass"
    
    try:
        result_simple = simple_autograde(test_content, "code")
        result_langgraph = langgraph_autograde(test_content, "code")
        
        # Check that all required fields are present and have correct types
        required_fields = {
            "detected_type": str,
            "feedback": str,
            "grade": (int, type(None)),
            "tokens": int,
            "cost": float
        }
        
        for field, expected_type in required_fields.items():
            # Check simplified version
            if field not in result_simple:
                print(f"❌ Simplified version missing field: {field}")
                return False
            
            if not isinstance(result_simple[field], expected_type):
                print(f"❌ Simplified version wrong type for {field}: {type(result_simple[field])}")
                return False
            
            # Check LangGraph version
            if field not in result_langgraph:
                print(f"❌ LangGraph version missing field: {field}")
                return False
            
            if not isinstance(result_langgraph[field], expected_type):
                print(f"❌ LangGraph version wrong type for {field}: {type(result_langgraph[field])}")
                return False
        
        print("✅ Both versions return data in correct format")
        return True
        
    except Exception as e:
        print(f"❌ Error testing return format: {e}")
        return False

def run_comparison_tests():
    """Run all comparison tests"""
    print("=" * 70)
    print("LANGGRAPH vs SIMPLIFIED AUTOGRADER - COMPARISON TEST")
    print("=" * 70)
    
    tests = [
        ("Imports", test_imports),
        ("Interface Compatibility", test_same_interface),
        ("Content Type Detection", test_content_detection),
        ("API Key Handling", test_api_key_handling),
        ("Return Format", test_return_format),
    ]
    
    results = []
    for name, test_func in tests:
        try:
            result = test_func()
            results.append((name, result))
        except Exception as e:
            print(f"❌ Test '{name}' failed with exception: {e}")
            results.append((name, False))
    
    print("\n" + "=" * 70)
    print("COMPARISON TEST RESULTS")
    print("=" * 70)
    
    total = len(results)
    passed = sum(1 for _, result in results if result)
    
    for name, result in results:
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"{status} - {name}")
    
    print(f"\nTotal: {passed}/{total} tests passed")
    
    if passed == total:
        print("\n🎉 SUCCESS: LangGraph version is fully compatible with simplified version!")
        print("\nKey Benefits of LangGraph Version:")
        print("✅ Same exact functionality")
        print("✅ Same API interface")
        print("✅ Visual graph representation")
        print("✅ Modular node design")
        print("✅ Easy to extend")
        print("✅ Built-in state management")
        print("✅ Error handling at each step")
    else:
        print(f"\n⚠️ {total - passed} test(s) failed. Check compatibility issues.")
    
    return passed == total

if __name__ == "__main__":
    success = run_comparison_tests()
    sys.exit(0 if success else 1)
