# Overview

This is a thermal badge printing system that consumes print jobs from a RabbitMQ message queue, processes PDF badge designs, and sends them to a network-connected thermal printer. The system acts as a background service that continuously monitors for new print jobs and automatically processes them.

# User Preferences

Preferred communication style: Simple, everyday language.

# System Architecture

## Application Type
**Microservice/Background Worker**
- Runs as a standalone service that processes messages from a queue
- No frontend interface - purely backend processing
- Designed for reliability with retry logic and connection handling

## Message Queue Integration
**RabbitMQ Consumer Pattern**
- Uses blocking connection with heartbeat monitoring (600s) and blocked connection timeout (300s)
- Queue is declared as durable for message persistence
- Messages expected to contain base64-encoded PDF data
- Implements callback-based message processing

**Rationale**: RabbitMQ provides reliable message delivery for print jobs, allowing the system to scale horizontally and handle asynchronous printing requests from multiple sources.

## PDF Processing Pipeline
**Multi-stage image conversion**
1. PDF to image conversion using pdf2image at 203 DPI (thermal printer standard)
2. Automatic resizing to printer width (max 576px)
3. Monochrome conversion with threshold-based black/white mapping

**Rationale**: Thermal printers require specific image formats and resolutions. The 203 DPI matches standard thermal printer capabilities, and monochrome conversion ensures clean output on black/white thermal paper.

## Printer Communication
**Network Printer Protocol**
- Uses python-escpos library for ESC/POS command generation
- TCP socket connection on port 9100 (standard RAW printing port)
- Fallback to raw socket implementation if escpos fails
- High-density printing enabled for better quality
- Automatic paper cutting after each print

**Rationale**: ESC/POS is the industry standard for thermal printers. Network-based printing allows the service to run on any machine with network access to the printer.

## Error Handling & Resilience
**Multi-tier retry strategy**
- Print job messages: 3 retry attempts with x-retry-count header tracking
- RabbitMQ connection: 10 retry attempts with exponential backoff (capped at 30s)
- Printer connection: 3 retry attempts with exponential backoff
- Iterative restart loop: Prevents stack exhaustion during prolonged outages
- Bounded retry for poison messages: Prevents infinite requeue loops
- Automatic resource cleanup between restart attempts

**Rationale**: Network services are inherently unreliable. The multi-tier retry mechanism with exponential backoff prevents overwhelming failed services while allowing recovery from temporary issues. Bounded retries prevent poison messages from starving the queue.

## Configuration Management
**Environment-based configuration**
- All connection parameters configurable via environment variables
- Sensible defaults for development (localhost, guest credentials)
- Configurable logging levels

**Rationale**: Environment variables allow easy deployment across different environments without code changes, following 12-factor app principles.

# External Dependencies

## Message Queue
- **RabbitMQ** (pika 1.3.2): Message broker for print job queue
  - Connection details: host, port, vhost, credentials
  - Queue: `badge_print_queue` (configurable)

## PDF Processing
- **pdf2image** (1.17.0): PDF to image conversion
  - Requires system dependency: poppler-utils
- **PyPDF2** (3.0.1): PDF manipulation utilities
- **Pillow** (11.3.0): Image processing and manipulation

## Printer Integration  
- **python-escpos** (3.1): ESC/POS thermal printer command library
  - Network printer communication over TCP
  - Default port: 9100 (RAW printing protocol)

## System Dependencies
- **poppler-utils**: Required by pdf2image for PDF rendering
  - Installation varies by OS (apt-get, brew, etc.)

## Configuration
- **python-dotenv** (1.1.1): Environment variable management from .env files

# Deployment

## Containerization
**OCI-Compliant Docker Container**
- Dockerfile based on python:3.11-slim
- Includes poppler-utils system dependency for PDF processing
- All Python dependencies specified in requirements.txt
- .dockerignore to exclude unnecessary files from container image

**Kubernetes Ready**
- Designed to run as a stateless background worker in Kubernetes
- Self-healing with automatic reconnection and restart capabilities
- Environment-based configuration for easy deployment across environments
- Continuous operation with built-in resilience for service outages

## Recent Changes (2025-10-07)
- Implemented production-ready error handling and retry mechanisms
- Added iterative restart loop to prevent stack exhaustion
- Implemented bounded retry for poison messages
- Created OCI-compliant containerization with Dockerfile
- Added exponential backoff for connection failures
- Ensured proper resource cleanup between restart attempts