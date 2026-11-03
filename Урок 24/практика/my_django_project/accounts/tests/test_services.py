from accounts.services import send_welcome_email


def test_send_welcome_email_success(mocker):
    mock_post = mocker.patch('accounts.services.requests.post')
    mock_post.return_value.status_code = 200
    result = send_welcome_email("test@example.com")
    assert result is True
    mock_post.assert_called_once()
    _, kwargs = mock_post.call_args
    assert kwargs['data']['to'] == "test@example.com"
