import pytest
import json
from defense.agent import app, r, ADMIN_TOKEN, ACTIONS_LOG_PATH
from unittest.mock import patch, mock_open

@pytest.fixture
def client():
    app.config['TESTING'] = True
    with app.test_client() as client:
        yield client

def test_approve_endpoint(client):
    # Mock Redis
    with patch.object(r, 'hget') as mock_hget, \
         patch.object(r, 'hset') as mock_hset, \
         patch.object(r, 'rpush') as mock_rpush, \
         patch.object(r, 'expire') as mock_expire, \
         patch('builtins.open', mock_open()) as mock_file:
        mock_hget.return_value = json.dumps({"id": "test-id", "status": "pending"})
        response = client.post('/defense/approve', 
                               headers={'Authorization': f'Bearer {ADMIN_TOKEN}'},
                               json={'id': 'test-id', 'by': 'test'})
        assert response.status_code == 200
        data = json.loads(response.data)
        assert data['status'] == 'approved'
        mock_hset.assert_called()
        mock_rpush.assert_called_with('defense:approvals:test-id', 'test')

def test_reject_endpoint(client):
    with patch.object(r, 'hget') as mock_hget, \
         patch.object(r, 'hset') as mock_hset, \
         patch('builtins.open', mock_open()) as mock_file:
        mock_hget.return_value = json.dumps({"id": "test-id", "status": "pending"})
        response = client.post('/defense/reject', 
                               headers={'Authorization': f'Bearer {ADMIN_TOKEN}'},
                               json={'id': 'test-id', 'by': 'test'})
        assert response.status_code == 200
        data = json.loads(response.data)
        assert data['status'] == 'rejected'
        mock_hset.assert_called()

def test_audit_endpoint(client):
    with patch('os.path.exists') as mock_exists, \
         patch('builtins.open', mock_open(read_data='{"test": "data"}\n')) as mock_file:
        mock_exists.return_value = True
        response = client.get('/defense/audit', 
                              headers={'Authorization': f'Bearer {ADMIN_TOKEN}'})
        assert response.status_code == 200
        data = json.loads(response.data)
        assert len(data) > 0

def test_unauthorized(client):
    response = client.post('/defense/approve', json={'id': 'test'})
    assert response.status_code == 401