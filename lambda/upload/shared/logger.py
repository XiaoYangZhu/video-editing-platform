"""
Shared logging utility for structured JSON logging
"""
import json
import logging
import sys
from datetime import datetime
from typing import Any, Dict, Optional


class StructuredLogger:
    """
    Structured logger that outputs JSON formatted logs for CloudWatch
    """
    
    def __init__(self, name: str, level: int = logging.INFO):
        """
        Initialize structured logger
        
        Args:
            name: Logger name (typically __name__)
            level: Logging level (default: INFO)
        """
        self.logger = logging.getLogger(name)
        self.logger.setLevel(level)
        
        # Remove existing handlers
        self.logger.handlers = []
        
        # Create console handler with JSON formatter
        handler = logging.StreamHandler(sys.stdout)
        handler.setLevel(level)
        
        # Set formatter to output JSON
        handler.setFormatter(JsonFormatter())
        
        self.logger.addHandler(handler)
        self.logger.propagate = False
    
    def _log(self, level: str, message: str, **kwargs):
        """
        Internal log method that adds structured data
        
        Args:
            level: Log level (INFO, WARNING, ERROR, etc.)
            message: Log message
            **kwargs: Additional structured data
        """
        log_data = {
            'timestamp': datetime.utcnow().isoformat() + 'Z',
            'level': level,
            'message': message,
            **kwargs
        }
        
        # Use appropriate logging method
        if level == 'DEBUG':
            self.logger.debug(json.dumps(log_data))
        elif level == 'INFO':
            self.logger.info(json.dumps(log_data))
        elif level == 'WARNING':
            self.logger.warning(json.dumps(log_data))
        elif level == 'ERROR':
            self.logger.error(json.dumps(log_data))
        elif level == 'CRITICAL':
            self.logger.critical(json.dumps(log_data))
    
    def info(self, message: str, **kwargs):
        """Log info message with structured data"""
        self._log('INFO', message, **kwargs)
    
    def warning(self, message: str, **kwargs):
        """Log warning message with structured data"""
        self._log('WARNING', message, **kwargs)
    
    def error(self, message: str, error: Optional[Exception] = None, **kwargs):
        """
        Log error message with structured data and optional exception
        
        Args:
            message: Error message
            error: Optional exception object
            **kwargs: Additional structured data
        """
        if error:
            kwargs['error_type'] = type(error).__name__
            kwargs['error_message'] = str(error)
            
            # Add stack trace if available
            import traceback
            kwargs['stack_trace'] = traceback.format_exc()
        
        self._log('ERROR', message, **kwargs)
    
    def debug(self, message: str, **kwargs):
        """Log debug message with structured data"""
        self._log('DEBUG', message, **kwargs)


class JsonFormatter(logging.Formatter):
    """
    Custom formatter that outputs logs as JSON
    """
    
    def format(self, record: logging.LogRecord) -> str:
        """
        Format log record as JSON
        
        Args:
            record: Log record
            
        Returns:
            JSON formatted log string
        """
        # If message is already JSON, return as-is
        try:
            json.loads(record.getMessage())
            return record.getMessage()
        except (json.JSONDecodeError, ValueError):
            # Not JSON, wrap in JSON structure
            log_data = {
                'timestamp': datetime.utcnow().isoformat() + 'Z',
                'level': record.levelname,
                'message': record.getMessage(),
                'logger': record.name
            }
            
            # Add exception info if present
            if record.exc_info:
                log_data['exception'] = self.formatException(record.exc_info)
            
            return json.dumps(log_data)


def get_logger(name: str, level: int = logging.INFO) -> StructuredLogger:
    """
    Get or create a structured logger
    
    Args:
        name: Logger name (typically __name__)
        level: Logging level (default: INFO)
        
    Returns:
        StructuredLogger instance
    """
    return StructuredLogger(name, level)


def log_request(logger: StructuredLogger, event: Dict[str, Any], context: Any = None):
    """
    Log incoming Lambda request
    
    Args:
        logger: StructuredLogger instance
        event: Lambda event
        context: Lambda context (optional)
    """
    log_data = {
        'event_type': 'request',
        'request_id': context.aws_request_id if context else None,
        'function_name': context.function_name if context else None,
    }
    
    # Add relevant event data (sanitize sensitive info)
    if 'body' in event:
        try:
            body = json.loads(event['body']) if isinstance(event['body'], str) else event['body']
            # Remove sensitive fields if any
            sanitized_body = {k: v for k, v in body.items() if k not in ['password', 'token', 'secret']}
            log_data['request_body'] = sanitized_body
        except:
            log_data['request_body'] = 'Unable to parse'
    
    if 'pathParameters' in event:
        log_data['path_parameters'] = event['pathParameters']
    
    if 'queryStringParameters' in event:
        log_data['query_parameters'] = event['queryStringParameters']
    
    logger.info('Lambda request received', **log_data)


def log_response(logger: StructuredLogger, response: Dict[str, Any], context: Any = None):
    """
    Log Lambda response
    
    Args:
        logger: StructuredLogger instance
        response: Lambda response
        context: Lambda context (optional)
    """
    log_data = {
        'event_type': 'response',
        'request_id': context.aws_request_id if context else None,
        'status_code': response.get('statusCode'),
    }
    
    # Add response body if present (sanitize sensitive info)
    if 'body' in response:
        try:
            body = json.loads(response['body']) if isinstance(response['body'], str) else response['body']
            # Remove sensitive fields if any
            sanitized_body = {k: v for k, v in body.items() if k not in ['uploadFields', 'synthesizedVideoUrl']}
            log_data['response_body'] = sanitized_body
        except:
            log_data['response_body'] = 'Unable to parse'
    
    logger.info('Lambda response sent', **log_data)
