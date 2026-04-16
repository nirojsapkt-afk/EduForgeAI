"""
EduForge AI Backend API Tests
Tests for: Auth, Guest tracking, AI Generation, Generations CRUD, Export
"""
import pytest
import requests
import os
import time
import uuid

BASE_URL = os.environ.get('REACT_APP_BACKEND_URL', '').rstrip('/')

# Test user credentials
TEST_USER_EMAIL = f"testuser_{uuid.uuid4().hex[:8]}@example.com"
TEST_USER_PASSWORD = "password123"
TEST_USER_NAME = "Test User"

# Admin credentials from test_credentials.md
ADMIN_EMAIL = "admin@eduforge.com"
ADMIN_PASSWORD = "admin123"


class TestHealthCheck:
    """Health check endpoint tests"""
    
    def test_api_root(self):
        """Test API root endpoint returns 200"""
        response = requests.get(f"{BASE_URL}/api/")
        assert response.status_code == 200
        data = response.json()
        assert "message" in data
        print(f"✓ API root returns: {data}")


class TestAuthRegister:
    """User registration tests"""
    
    def test_register_new_user(self):
        """Test registering a new user"""
        response = requests.post(f"{BASE_URL}/api/auth/register", json={
            "email": TEST_USER_EMAIL,
            "password": TEST_USER_PASSWORD,
            "name": TEST_USER_NAME
        })
        assert response.status_code == 200, f"Register failed: {response.text}"
        data = response.json()
        assert "id" in data
        assert data["email"] == TEST_USER_EMAIL.lower()
        assert data["name"] == TEST_USER_NAME
        assert data["role"] == "user"
        # Check cookies are set
        assert "access_token" in response.cookies
        assert "refresh_token" in response.cookies
        print(f"✓ User registered: {data['email']}")
    
    def test_register_duplicate_email(self):
        """Test registering with existing email fails"""
        response = requests.post(f"{BASE_URL}/api/auth/register", json={
            "email": TEST_USER_EMAIL,
            "password": "anotherpassword",
            "name": "Another User"
        })
        assert response.status_code == 400
        data = response.json()
        assert "already registered" in data["detail"].lower()
        print(f"✓ Duplicate email rejected correctly")


class TestAuthLogin:
    """User login tests"""
    
    def test_login_success(self):
        """Test login with valid credentials"""
        response = requests.post(f"{BASE_URL}/api/auth/login", json={
            "email": ADMIN_EMAIL,
            "password": ADMIN_PASSWORD
        })
        assert response.status_code == 200, f"Login failed: {response.text}"
        data = response.json()
        assert "id" in data
        assert data["email"] == ADMIN_EMAIL
        assert "access_token" in response.cookies
        assert "refresh_token" in response.cookies
        print(f"✓ Admin login successful: {data['email']}")
    
    def test_login_invalid_password(self):
        """Test login with wrong password"""
        response = requests.post(f"{BASE_URL}/api/auth/login", json={
            "email": ADMIN_EMAIL,
            "password": "wrongpassword"
        })
        assert response.status_code == 401
        data = response.json()
        assert "invalid" in data["detail"].lower()
        print(f"✓ Invalid password rejected correctly")
    
    def test_login_nonexistent_user(self):
        """Test login with non-existent email"""
        response = requests.post(f"{BASE_URL}/api/auth/login", json={
            "email": "nonexistent@example.com",
            "password": "anypassword"
        })
        assert response.status_code == 401
        print(f"✓ Non-existent user rejected correctly")


class TestAuthMe:
    """Get current user tests"""
    
    def test_get_me_authenticated(self):
        """Test getting current user with valid session"""
        session = requests.Session()
        # Login first
        login_resp = session.post(f"{BASE_URL}/api/auth/login", json={
            "email": ADMIN_EMAIL,
            "password": ADMIN_PASSWORD
        })
        assert login_resp.status_code == 200
        
        # Get current user
        me_resp = session.get(f"{BASE_URL}/api/auth/me")
        assert me_resp.status_code == 200
        data = me_resp.json()
        assert data["email"] == ADMIN_EMAIL
        assert "password_hash" not in data  # Should not expose password
        print(f"✓ Get me returns user: {data['email']}")
    
    def test_get_me_unauthenticated(self):
        """Test getting current user without auth"""
        response = requests.get(f"{BASE_URL}/api/auth/me")
        assert response.status_code == 401
        print(f"✓ Unauthenticated /me returns 401")


class TestAuthLogout:
    """Logout tests"""
    
    def test_logout(self):
        """Test logout clears cookies"""
        session = requests.Session()
        # Login first
        login_resp = session.post(f"{BASE_URL}/api/auth/login", json={
            "email": ADMIN_EMAIL,
            "password": ADMIN_PASSWORD
        })
        assert login_resp.status_code == 200
        
        # Logout
        logout_resp = session.post(f"{BASE_URL}/api/auth/logout")
        assert logout_resp.status_code == 200
        data = logout_resp.json()
        assert data["message"] == "Logged out"
        
        # Verify can't access protected route
        me_resp = session.get(f"{BASE_URL}/api/auth/me")
        assert me_resp.status_code == 401
        print(f"✓ Logout successful, session cleared")


class TestGuestTracking:
    """Guest usage tracking tests"""
    
    def test_guest_remaining_initial(self):
        """Test guest remaining returns 3 for new fingerprint"""
        unique_fp = f"test_fp_{uuid.uuid4().hex}"
        response = requests.get(f"{BASE_URL}/api/guest/remaining?fp={unique_fp}")
        assert response.status_code == 200
        data = response.json()
        assert data["remaining"] == 3
        assert data["used"] == 0
        print(f"✓ Guest remaining: {data['remaining']}")


class TestAIGeneration:
    """AI content generation tests"""
    
    def test_generate_worksheet_authenticated(self):
        """Test generating a worksheet as authenticated user"""
        session = requests.Session()
        # Login
        login_resp = session.post(f"{BASE_URL}/api/auth/login", json={
            "email": ADMIN_EMAIL,
            "password": ADMIN_PASSWORD
        })
        assert login_resp.status_code == 200
        
        # Generate worksheet
        gen_resp = session.post(f"{BASE_URL}/api/generate", json={
            "subject": "Mathematics",
            "grade_level": "5th Grade",
            "topic": "Fractions",
            "difficulty": "medium",
            "num_questions": 5,
            "gen_type": "worksheet"
        }, timeout=60)
        
        assert gen_resp.status_code == 200, f"Generation failed: {gen_resp.text}"
        data = gen_resp.json()
        assert "content" in data
        assert len(data["content"]) > 100  # Should have substantial content
        assert data["gen_type"] == "worksheet"
        assert data["gen_id"] is not None  # Should be saved for auth user
        print(f"✓ Worksheet generated, content length: {len(data['content'])}")
    
    def test_generate_quiz_authenticated(self):
        """Test generating a quiz as authenticated user"""
        session = requests.Session()
        # Login
        login_resp = session.post(f"{BASE_URL}/api/auth/login", json={
            "email": ADMIN_EMAIL,
            "password": ADMIN_PASSWORD
        })
        assert login_resp.status_code == 200
        
        # Generate quiz
        gen_resp = session.post(f"{BASE_URL}/api/generate", json={
            "subject": "Science",
            "grade_level": "6th Grade",
            "topic": "Photosynthesis",
            "difficulty": "easy",
            "num_questions": 5,
            "gen_type": "quiz"
        }, timeout=60)
        
        assert gen_resp.status_code == 200, f"Generation failed: {gen_resp.text}"
        data = gen_resp.json()
        assert "content" in data
        assert data["gen_type"] == "quiz"
        print(f"✓ Quiz generated, content length: {len(data['content'])}")
    
    def test_generate_guest_limit(self):
        """Test guest generation limit enforcement"""
        unique_fp = f"test_limit_{uuid.uuid4().hex}"
        
        # Use up 3 generations
        for i in range(3):
            response = requests.post(f"{BASE_URL}/api/generate?fp={unique_fp}", json={
                "subject": "Math",
                "grade_level": "3rd Grade",
                "topic": "Addition",
                "difficulty": "easy",
                "num_questions": 5,
                "gen_type": "worksheet"
            }, timeout=60)
            if response.status_code != 200:
                # May hit rate limit, skip this test
                pytest.skip(f"Generation {i+1} failed, possibly rate limited")
            print(f"  Guest generation {i+1}/3 completed")
            time.sleep(2)  # Avoid rate limiting
        
        # 4th should fail
        response = requests.post(f"{BASE_URL}/api/generate?fp={unique_fp}", json={
            "subject": "Math",
            "grade_level": "3rd Grade",
            "topic": "Subtraction",
            "difficulty": "easy",
            "num_questions": 5,
            "gen_type": "worksheet"
        }, timeout=60)
        assert response.status_code == 403
        data = response.json()
        assert "limit" in data["detail"].lower()
        print(f"✓ Guest limit enforced after 3 generations")


class TestGenerationsCRUD:
    """Generations CRUD tests"""
    
    def test_list_generations(self):
        """Test listing user's generations"""
        session = requests.Session()
        # Login
        login_resp = session.post(f"{BASE_URL}/api/auth/login", json={
            "email": ADMIN_EMAIL,
            "password": ADMIN_PASSWORD
        })
        assert login_resp.status_code == 200
        
        # List generations
        list_resp = session.get(f"{BASE_URL}/api/generations")
        assert list_resp.status_code == 200
        data = list_resp.json()
        assert isinstance(data, list)
        print(f"✓ Listed {len(data)} generations")
    
    def test_get_generation_by_id(self):
        """Test getting a specific generation"""
        session = requests.Session()
        # Login
        login_resp = session.post(f"{BASE_URL}/api/auth/login", json={
            "email": ADMIN_EMAIL,
            "password": ADMIN_PASSWORD
        })
        assert login_resp.status_code == 200
        
        # List to get an ID
        list_resp = session.get(f"{BASE_URL}/api/generations")
        assert list_resp.status_code == 200
        generations = list_resp.json()
        
        if len(generations) == 0:
            pytest.skip("No generations to test")
        
        gen_id = generations[0]["id"]
        
        # Get by ID
        get_resp = session.get(f"{BASE_URL}/api/generations/{gen_id}")
        assert get_resp.status_code == 200
        data = get_resp.json()
        assert data["id"] == gen_id
        assert "content" in data
        print(f"✓ Got generation by ID: {gen_id[:8]}...")
    
    def test_delete_generation(self):
        """Test deleting a generation"""
        session = requests.Session()
        # Login
        login_resp = session.post(f"{BASE_URL}/api/auth/login", json={
            "email": ADMIN_EMAIL,
            "password": ADMIN_PASSWORD
        })
        assert login_resp.status_code == 200
        
        # Create a generation to delete
        gen_resp = session.post(f"{BASE_URL}/api/generate", json={
            "subject": "TEST_DELETE",
            "grade_level": "1st Grade",
            "topic": "TEST_DELETE_TOPIC",
            "difficulty": "easy",
            "num_questions": 5,
            "gen_type": "worksheet"
        }, timeout=60)
        
        if gen_resp.status_code != 200:
            pytest.skip("Could not create generation to delete")
        
        gen_id = gen_resp.json()["gen_id"]
        
        # Delete
        del_resp = session.delete(f"{BASE_URL}/api/generations/{gen_id}")
        assert del_resp.status_code == 200
        
        # Verify deleted
        get_resp = session.get(f"{BASE_URL}/api/generations/{gen_id}")
        assert get_resp.status_code == 404
        print(f"✓ Generation deleted and verified")
    
    def test_list_generations_unauthenticated(self):
        """Test listing generations without auth fails"""
        response = requests.get(f"{BASE_URL}/api/generations")
        assert response.status_code == 401
        print(f"✓ Unauthenticated list returns 401")


class TestExport:
    """Export functionality tests"""
    
    def test_export_pdf(self):
        """Test exporting content as PDF"""
        response = requests.post(f"{BASE_URL}/api/export/pdf", json={
            "content": "# Test Worksheet\n\n1. What is 2+2?\n\nA) 3\nB) 4\nC) 5\nD) 6",
            "title": "Test_Worksheet",
            "format": "pdf"
        })
        assert response.status_code == 200
        assert response.headers["content-type"] == "application/pdf"
        assert len(response.content) > 0
        print(f"✓ PDF exported, size: {len(response.content)} bytes")
    
    def test_export_docx(self):
        """Test exporting content as DOCX"""
        response = requests.post(f"{BASE_URL}/api/export/docx", json={
            "content": "# Test Quiz\n\n## Question 1\nWhat is the capital of France?\n\n**Answer:** Paris",
            "title": "Test_Quiz",
            "format": "docx"
        })
        assert response.status_code == 200
        assert "wordprocessingml" in response.headers["content-type"]
        assert len(response.content) > 0
        print(f"✓ DOCX exported, size: {len(response.content)} bytes")


class TestBruteForceProtection:
    """Brute force lockout tests"""
    
    def test_lockout_after_5_failures(self):
        """Test account lockout after 5 failed attempts"""
        unique_email = f"lockout_test_{uuid.uuid4().hex[:8]}@example.com"
        
        # Create user first
        reg_resp = requests.post(f"{BASE_URL}/api/auth/register", json={
            "email": unique_email,
            "password": "correctpassword",
            "name": "Lockout Test"
        })
        assert reg_resp.status_code == 200
        
        # Make 5 failed attempts
        for i in range(5):
            response = requests.post(f"{BASE_URL}/api/auth/login", json={
                "email": unique_email,
                "password": "wrongpassword"
            })
            assert response.status_code == 401
            print(f"  Failed attempt {i+1}/5")
        
        # 6th attempt should be locked out
        response = requests.post(f"{BASE_URL}/api/auth/login", json={
            "email": unique_email,
            "password": "wrongpassword"
        })
        assert response.status_code == 429
        data = response.json()
        assert "too many" in data["detail"].lower()
        print(f"✓ Account locked after 5 failed attempts")


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
