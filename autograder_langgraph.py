# autograder_langgraph.py
# LangGraph version that replicates the exact same functionality as autograder_simplified.py
# Same pipeline: Extract → Detect → Grade → Return

import os
import re
import io
import base64
from typing import Optional, Dict, Any, TypedDict
import fitz  # PyMuPDF for PDF extraction
from openai import OpenAI

# LangGraph imports
from langgraph.graph import StateGraph, END
from langgraph.graph.message import add_messages
from langchain_core.messages import HumanMessage, SystemMessage

# Try to import docx for Word document support
try:
    from docx import Document
    DOCX_AVAILABLE = True
except ImportError:
    DOCX_AVAILABLE = False

# ============================================================================
# CONFIGURATION (Same as simplified version)
# ============================================================================

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "sk-")
MODEL_NAME = "gpt-4o"
client = OpenAI(api_key=OPENAI_API_KEY)

# ============================================================================
# STATE DEFINITION (Replaces the simple dict approach)
# ============================================================================

class AutograderState(TypedDict):
    """State for the autograder pipeline - mirrors the simplified version's return format"""
    # Input
    content: str
    content_type: Optional[str]
    user_id: str
    
    # File handling (for file uploads)
    file_bytes: Optional[bytes]
    filename: Optional[str]
    
    # Processing steps
    detected_type: str
    feedback: str
    grade: Optional[int]
    tokens: int
    cost: float
    
    # Error handling
    error: Optional[str]

# ============================================================================
# HELPER FUNCTIONS (Same as simplified version)
# ============================================================================

def extract_text_from_pdf_bytes(pdf_bytes: bytes) -> str:
    """Extract text from PDF bytes."""
    try:
        doc = fitz.open(stream=pdf_bytes, filetype="pdf")
        text = ""
        for page in doc:
            text += page.get_text()
        doc.close()
        return text.strip()
    except Exception as e:
        return f"⚠️ PDF extraction failed: {e}"

def extract_text_from_docx_bytes(docx_bytes: bytes) -> str:
    """Extract text from Word document bytes."""
    if not DOCX_AVAILABLE:
        return "⚠️ Word document support not available. Install python-docx: pip install python-docx"
    
    try:
        doc = Document(io.BytesIO(docx_bytes))
        text = "\n".join([paragraph.text for paragraph in doc.paragraphs])
        return text.strip()
    except Exception as e:
        return f"⚠️ Word document extraction failed: {e}"

def detect_content_type(text: str) -> str:
    """Detect if text is code, math, or normal text."""
    if not text or not text.strip():
        return "text"
    
    # Check for code keywords
    code_keywords = [
        "def ", "class ", "import ", "print(", "if ", "for ", "while ",
        "function", "const ", "let ", "var ", "public ", "private ",
        "return ", "void ", "#include"
    ]
    if any(k in text for k in code_keywords):
        return "code"
    
    # Check for math symbols/patterns
    math_indicators = ["=", "∫", "∑", "√", "π", "sin", "cos", "tan", "log", "lim", "dx", "dy"]
    if any(m in text for m in math_indicators):
        # More specific check: count math vs regular equals
        if text.count("=") > 2 or any(m in text for m in ["∫", "∑", "√", "π", "lim"]):
            return "math"
    
    return "text"

# ============================================================================
# LANGGRAPH NODES (Each node does one step of the pipeline)
# ============================================================================

def extract_text_node(state: AutograderState) -> AutograderState:
    """
    Node 1: Extract text from files or use provided content
    """
    try:
        # If we have file bytes, extract text based on file type
        if state.get("file_bytes") and state.get("filename"):
            filename = state["filename"].lower()
            
            if filename.endswith(".pdf"):
                content = extract_text_from_pdf_bytes(state["file_bytes"])
            elif filename.endswith((".docx", ".doc")):
                content = extract_text_from_docx_bytes(state["file_bytes"])
            else:
                # Text-based files (.py, .txt, .java, .cpp, etc.)
                try:
                    content = state["file_bytes"].decode("utf-8")
                except:
                    content = state["file_bytes"].decode("latin-1", errors="ignore")
        else:
            # Use provided content directly
            content = state.get("content", "")
        
        return {
            **state,
            "content": content,
            "error": None
        }
    except Exception as e:
        return {
            **state,
            "content": "",
            "error": f"Text extraction failed: {e}"
        }

def detect_type_node(state: AutograderState) -> AutograderState:
    """
    Node 2: Detect content type (code/math/text)
    """
    try:
        content = state.get("content", "")
        content_type = state.get("content_type")
        
        # Use provided type or auto-detect
        detected_type = content_type if content_type else detect_content_type(content)
        
        return {
            **state,
            "detected_type": detected_type,
            "error": None
        }
    except Exception as e:
        return {
            **state,
            "detected_type": "text",
            "error": f"Type detection failed: {e}"
        }

def grade_content_node(state: AutograderState) -> AutograderState:
    """
    Node 3: Generate AI feedback and extract grade
    """
    try:
        content_type = state.get("detected_type", "text")
        content = state.get("content", "")
        
        # Check if API key is configured
        if not OPENAI_API_KEY or OPENAI_API_KEY == "sk-":
            return {
                **state,
                "feedback": "⚠️ OpenAI API key not configured. Please set OPENAI_API_KEY environment variable.",
                "grade": None,
                "tokens": 0,
                "cost": 0.0,
                "error": None
            }
        
        # Create system prompt (same as simplified version)
        system_prompt = f"""You are an expert {content_type} grader. 
Give informative, constructive feedback in 30-50 words.
Always respond in plain text ending with the line:
'FINAL GRADE: <number>/100'

Example:
---
## FEEDBACK
The code meets most requirements but lacks edge case handling and comments.
Consider adding input validation.
FINAL GRADE: 87/100
---
"""
        
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": content}
        ]
        
        response = client.chat.completions.create(
            model=MODEL_NAME,
            messages=messages,
            temperature=0.1,
            max_tokens=1500
        )
        
        feedback_text = response.choices[0].message.content
        
        # Calculate token usage and cost (same as simplified version)
        usage = getattr(response, "usage", None)
        tokens_used = 0
        cost = 0.0
        
        if usage:
            tokens_used = usage.total_tokens
            # Approximate cost for gpt-4o: $0.005 per 1K input, $0.015 per 1K output
            cost = (usage.prompt_tokens * 0.005 + usage.completion_tokens * 0.015) / 1000
        
        # Extract grade from feedback (same regex as simplified version)
        grade = None
        match = re.search(r"(\d{1,3})\s*/\s*100", feedback_text)
        if match:
            grade = int(match.group(1))
        
        return {
            **state,
            "feedback": feedback_text,
            "grade": grade,
            "tokens": tokens_used,
            "cost": round(cost, 6),
            "error": None
        }
    
    except Exception as e:
        return {
            **state,
            "feedback": f"⚠️ AI feedback failed: {e}",
            "grade": None,
            "tokens": 0,
            "cost": 0.0,
            "error": f"AI grading failed: {e}"
        }

# ============================================================================
# LANGGRAPH GRAPH DEFINITION
# ============================================================================

def create_autograder_graph() -> StateGraph:
    """
    Create the LangGraph that replicates the simplified autograder pipeline
    """
    # Create the graph
    graph = StateGraph(AutograderState)
    
    # Add nodes (each represents one step in the pipeline)
    graph.add_node("extract_text", extract_text_node)
    graph.add_node("detect_type", detect_type_node)
    graph.add_node("grade_content", grade_content_node)
    
    # Define the linear flow (same as simplified version)
    graph.set_entry_point("extract_text")
    graph.add_edge("extract_text", "detect_type")
    graph.add_edge("detect_type", "grade_content")
    graph.add_edge("grade_content", END)
    
    return graph

# ============================================================================
# PUBLIC API FUNCTIONS (Same interface as simplified version)
# ============================================================================

def autograde_text_langgraph(content: str, content_type: Optional[str] = None, user_id: str = "anonymous") -> Dict[str, Any]:
    """
    LangGraph version of autograde_text - produces identical results
    
    Args:
        content: The text content to grade
        content_type: Optional type hint ("code", "math", "text"). Auto-detected if None.
        user_id: User identifier for token tracking
    
    Returns:
        Same format as autograder_simplified.py:
        {
            "detected_type": str,
            "feedback": str,
            "grade": int or None,
            "tokens": int,
            "cost": float
        }
    """
    # Create and compile the graph
    graph = create_autograder_graph()
    app = graph.compile()
    
    # Initial state
    initial_state = AutograderState(
        content=content,
        content_type=content_type,
        user_id=user_id,
        file_bytes=None,
        filename=None,
        detected_type="text",
        feedback="",
        grade=None,
        tokens=0,
        cost=0.0,
        error=None
    )
    
    # Run the graph
    final_state = app.invoke(initial_state)
    
    # Return in the same format as simplified version
    return {
        "detected_type": final_state["detected_type"],
        "feedback": final_state["feedback"],
        "grade": final_state["grade"],
        "tokens": final_state["tokens"],
        "cost": final_state["cost"]
    }

def autograde_file_langgraph(file_bytes: bytes, filename: str, user_id: str = "anonymous") -> Dict[str, Any]:
    """
    LangGraph version of autograde_file - produces identical results
    
    Args:
        file_bytes: File content as bytes
        filename: Original filename (used for extension detection)
        user_id: User identifier
    
    Returns:
        Same format as autograder_simplified.py
    """
    # Create and compile the graph
    graph = create_autograder_graph()
    app = graph.compile()
    
    # Initial state with file data
    initial_state = AutograderState(
        content="",  # Will be extracted from file
        content_type=None,
        user_id=user_id,
        file_bytes=file_bytes,
        filename=filename,
        detected_type="text",
        feedback="",
        grade=None,
        tokens=0,
        cost=0.0,
        error=None
    )
    
    # Run the graph
    final_state = app.invoke(initial_state)
    
    # Return in the same format as simplified version
    return {
        "detected_type": final_state["detected_type"],
        "feedback": final_state["feedback"],
        "grade": final_state["grade"],
        "tokens": final_state["tokens"],
        "cost": final_state["cost"]
    }

def autograde_base64_langgraph(base64_string: str, file_type: str = "text", user_id: str = "anonymous") -> Dict[str, Any]:
    """
    LangGraph version of autograde_base64 - produces identical results
    
    Args:
        base64_string: Base64-encoded file content
        file_type: "pdf", "docx", or "text"
        user_id: User identifier
    
    Returns:
        Same format as autograder_simplified.py
    """
    try:
        file_bytes = base64.b64decode(base64_string)
        
        # Determine filename based on file_type
        if file_type == "pdf":
            filename = "document.pdf"
        elif file_type == "docx":
            filename = "document.docx"
        else:
            filename = "document.txt"
        
        return autograde_file_langgraph(file_bytes, filename, user_id)
    
    except Exception as e:
        return {
            "detected_type": "error",
            "feedback": f"Invalid base64 data: {e}",
            "grade": None,
            "tokens": 0,
            "cost": 0.0
        }

# ============================================================================
# EXAMPLE USAGE AND TESTING
# ============================================================================

if __name__ == "__main__":
    print("=" * 70)
    print(" LANGGRAPH AUTOGRADER - Same functionality as simplified version")
    print("=" * 70)
    
    # Test 1: Grade Python code (same as simplified version)
    code_sample = """
def bubble_sort(arr):
    n = len(arr)
    for i in range(n):
        for j in range(n-i-1):
            if arr[j] > arr[j+1]:
                arr[j], arr[j+1] = arr[j+1], arr[j]
    return arr

result = bubble_sort([64, 34, 25, 12, 22, 11, 90])
print(result)
"""
    
    print("\n" + "=" * 60)
    print("Test 1: Grading Python code with LangGraph")
    print("=" * 60)
    result = autograde_text_langgraph(code_sample, content_type="code")
    print(f"Type: {result['detected_type']}")
    print(f"Grade: {result['grade']}/100")
    print(f"Tokens: {result['tokens']}")
    print(f"Cost: ${result['cost']}")
    print(f"\nFeedback:\n{result['feedback']}")
    
    # Test 2: Grade math (same as simplified version)
    math_sample = """
Solve: ∫(2x + 3)dx from 0 to 5

Solution:
= [x² + 3x] from 0 to 5
= (25 + 15) - (0)
= 40
"""
    
    print("\n" + "=" * 60)
    print("Test 2: Grading math with LangGraph")
    print("=" * 60)
    result = autograde_text_langgraph(math_sample, content_type="math")
    print(f"Type: {result['detected_type']}")
    print(f"Grade: {result['grade']}/100")
    print(f"Tokens: {result['tokens']}")
    print(f"Cost: ${result['cost']}")
    print(f"\nFeedback:\n{result['feedback']}")
    
    print("\n" + "=" * 60)
    print("LANGGRAPH FEATURES:")
    print("=" * 60)
    print("✅ Same exact functionality as simplified version")
    print("✅ Same API interface (autograde_text, autograde_file, autograde_base64)")
    print("✅ Same return format (detected_type, feedback, grade, tokens, cost)")
    print("✅ Visual graph representation")
    print("✅ Modular node design")
    print("✅ Easy to extend with additional nodes")
    print("✅ Built-in state management")
    print("✅ Error handling at each step")
    print("=" * 60)
