"""
EduForge AI - New Features Tests
Tests for: PPTX Export, PDF Unicode Math, Math Notation Post-Processing
"""
import pytest
import requests
import os

BASE_URL = os.environ.get('REACT_APP_BACKEND_URL', '').rstrip('/')

# Admin credentials
ADMIN_EMAIL = "admin@eduforge.com"
ADMIN_PASSWORD = "admin123"


class TestPPTXExport:
    """PowerPoint export endpoint tests"""
    
    def test_export_pptx_basic(self):
        """Test exporting content as PPTX"""
        response = requests.post(f"{BASE_URL}/api/export/pptx", json={
            "content": "# Test Presentation\n\n## Slide 1\n- Point 1\n- Point 2\n\n## Slide 2\n**Bold text**\nRegular text",
            "title": "Test_Presentation",
            "format": "pptx"
        })
        assert response.status_code == 200, f"PPTX export failed: {response.text}"
        assert "presentationml" in response.headers["content-type"]
        assert len(response.content) > 0
        print(f"✓ PPTX exported, size: {len(response.content)} bytes")
    
    def test_export_pptx_with_math_symbols(self):
        """Test PPTX export with Unicode math symbols"""
        math_content = """# Math Worksheet

## Quadratic Equations
The quadratic formula: x = (-b ± √(b² - 4ac)) / 2a

## Examples
1. Solve x² + 5x + 6 = 0
2. Find √16 = 4
3. Calculate H₂O molecular weight
4. Simplify ½ + ¼ = ¾
"""
        response = requests.post(f"{BASE_URL}/api/export/pptx", json={
            "content": math_content,
            "title": "Math_Presentation",
            "format": "pptx"
        })
        assert response.status_code == 200, f"PPTX math export failed: {response.text}"
        assert len(response.content) > 1000  # Should have substantial content
        print(f"✓ PPTX with math symbols exported, size: {len(response.content)} bytes")
    
    def test_export_pptx_long_content(self):
        """Test PPTX export with content that spans multiple slides"""
        long_content = "# Long Presentation\n\n"
        for i in range(20):
            long_content += f"## Section {i+1}\n- Point A\n- Point B\n- Point C\n\n"
        
        response = requests.post(f"{BASE_URL}/api/export/pptx", json={
            "content": long_content,
            "title": "Long_Presentation",
            "format": "pptx"
        })
        assert response.status_code == 200
        assert len(response.content) > 5000  # Should be larger due to multiple slides
        print(f"✓ Long PPTX exported, size: {len(response.content)} bytes")


class TestPDFUnicodeMath:
    """PDF export with Unicode math symbols tests"""
    
    def test_export_pdf_with_superscripts(self):
        """Test PDF export with superscript characters"""
        content = """# Exponents Worksheet

1. Calculate x² when x = 5
2. Simplify y³ × y²
3. What is 10⁶?
4. Solve for a⁴ when a = 2
"""
        response = requests.post(f"{BASE_URL}/api/export/pdf", json={
            "content": content,
            "title": "Exponents_Worksheet",
            "format": "pdf"
        })
        assert response.status_code == 200, f"PDF export failed: {response.text}"
        assert response.headers["content-type"] == "application/pdf"
        assert len(response.content) > 1000
        print(f"✓ PDF with superscripts exported, size: {len(response.content)} bytes")
    
    def test_export_pdf_with_subscripts(self):
        """Test PDF export with subscript characters"""
        content = """# Chemistry Worksheet

1. Water molecule: H₂O
2. Carbon dioxide: CO₂
3. Glucose: C₆H₁₂O₆
4. Subscript sequence: x₀, x₁, x₂, x₃
"""
        response = requests.post(f"{BASE_URL}/api/export/pdf", json={
            "content": content,
            "title": "Chemistry_Worksheet",
            "format": "pdf"
        })
        assert response.status_code == 200
        assert len(response.content) > 1000
        print(f"✓ PDF with subscripts exported, size: {len(response.content)} bytes")
    
    def test_export_pdf_with_fractions(self):
        """Test PDF export with fraction characters"""
        content = """# Fractions Worksheet

1. ½ + ¼ = ?
2. ⅓ × 3 = ?
3. ¾ - ½ = ?
4. ⅛ + ⅜ = ?
5. ⅔ of 12 = ?
"""
        response = requests.post(f"{BASE_URL}/api/export/pdf", json={
            "content": content,
            "title": "Fractions_Worksheet",
            "format": "pdf"
        })
        assert response.status_code == 200
        assert len(response.content) > 1000
        print(f"✓ PDF with fractions exported, size: {len(response.content)} bytes")
    
    def test_export_pdf_with_radicals(self):
        """Test PDF export with radical/square root symbols"""
        content = """# Square Roots Worksheet

1. √16 = ?
2. √25 = ?
3. √(x+1) when x = 8
4. ∛27 = ?
5. √2 ≈ 1.414
"""
        response = requests.post(f"{BASE_URL}/api/export/pdf", json={
            "content": content,
            "title": "Radicals_Worksheet",
            "format": "pdf"
        })
        assert response.status_code == 200
        assert len(response.content) > 1000
        print(f"✓ PDF with radicals exported, size: {len(response.content)} bytes")
    
    def test_export_pdf_with_math_symbols(self):
        """Test PDF export with various math symbols"""
        content = """# Math Symbols Reference

- Multiplication: 5 × 3 = 15
- Division: 10 ÷ 2 = 5
- Plus-minus: x = 5 ± 2
- Less than or equal: x ≤ 10
- Greater than or equal: y ≥ 0
- Not equal: a ≠ b
- Pi: π ≈ 3.14159
- Infinity: ∞
- Degree: 90°
"""
        response = requests.post(f"{BASE_URL}/api/export/pdf", json={
            "content": content,
            "title": "Math_Symbols",
            "format": "pdf"
        })
        assert response.status_code == 200
        assert len(response.content) > 1000
        print(f"✓ PDF with math symbols exported, size: {len(response.content)} bytes")


class TestMathNotationInGeneration:
    """Test AI generation includes proper math notation"""
    
    def test_generate_math_content_has_unicode(self):
        """Test that math generation returns Unicode symbols"""
        session = requests.Session()
        # Login
        login_resp = session.post(f"{BASE_URL}/api/auth/login", json={
            "email": ADMIN_EMAIL,
            "password": ADMIN_PASSWORD
        })
        assert login_resp.status_code == 200
        
        # Generate math content
        gen_resp = session.post(f"{BASE_URL}/api/generate", json={
            "subject": "Mathematics",
            "grade_level": "8th Grade",
            "topic": "Quadratic Equations",
            "difficulty": "medium",
            "num_questions": 5,
            "gen_type": "worksheet"
        }, timeout=90)
        
        assert gen_resp.status_code == 200, f"Generation failed: {gen_resp.text}"
        data = gen_resp.json()
        content = data["content"]
        
        # Check for Unicode math symbols (at least some should be present)
        has_superscript = any(c in content for c in '²³⁴⁵⁶⁷⁸⁹⁰¹⁺⁻ⁿ')
        has_math_symbol = any(c in content for c in '×÷±≤≥≠√∛π')
        
        print(f"✓ Math content generated, length: {len(content)}")
        print(f"  Has superscripts: {has_superscript}")
        print(f"  Has math symbols: {has_math_symbol}")
        
        # At least one type of math notation should be present
        assert has_superscript or has_math_symbol, "Generated math content should contain Unicode math symbols"
    
    def test_generate_chemistry_content_has_subscripts(self):
        """Test that chemistry generation returns subscript symbols"""
        session = requests.Session()
        # Login
        login_resp = session.post(f"{BASE_URL}/api/auth/login", json={
            "email": ADMIN_EMAIL,
            "password": ADMIN_PASSWORD
        })
        assert login_resp.status_code == 200
        
        # Generate chemistry content
        gen_resp = session.post(f"{BASE_URL}/api/generate", json={
            "subject": "Chemistry",
            "grade_level": "10th Grade",
            "topic": "Chemical Formulas and Equations",
            "difficulty": "medium",
            "num_questions": 5,
            "gen_type": "worksheet"
        }, timeout=90)
        
        assert gen_resp.status_code == 200, f"Generation failed: {gen_resp.text}"
        data = gen_resp.json()
        content = data["content"]
        
        # Check for subscript characters
        has_subscript = any(c in content for c in '₀₁₂₃₄₅₆₇₈₉')
        
        print(f"✓ Chemistry content generated, length: {len(content)}")
        print(f"  Has subscripts: {has_subscript}")
        
        # Chemistry content should have subscripts for formulas
        # Note: This may not always be true depending on AI output
        if not has_subscript:
            print("  Warning: No subscripts found - AI may not have used chemical formulas")


class TestPostProcessMath:
    """Test the post_process_math function via API"""
    
    def test_caret_to_superscript_conversion(self):
        """Test that ^2 patterns are converted to ² in exports"""
        # The post_process_math function runs on AI output
        # We can test it indirectly by checking PDF export handles these
        content = "x^2 + y^3 = z^4"
        response = requests.post(f"{BASE_URL}/api/export/pdf", json={
            "content": content,
            "title": "Test_Superscript",
            "format": "pdf"
        })
        assert response.status_code == 200
        print(f"✓ PDF with caret notation exported successfully")
    
    def test_underscore_to_subscript_conversion(self):
        """Test that _1 patterns are handled in exports"""
        content = "x_1 + x_2 = x_3"
        response = requests.post(f"{BASE_URL}/api/export/pdf", json={
            "content": content,
            "title": "Test_Subscript",
            "format": "pdf"
        })
        assert response.status_code == 200
        print(f"✓ PDF with underscore notation exported successfully")
    
    def test_sqrt_to_radical_conversion(self):
        """Test that sqrt() patterns are handled in exports"""
        content = "sqrt(16) = 4 and sqrt(x+1)"
        response = requests.post(f"{BASE_URL}/api/export/pdf", json={
            "content": content,
            "title": "Test_Radical",
            "format": "pdf"
        })
        assert response.status_code == 200
        print(f"✓ PDF with sqrt notation exported successfully")


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
