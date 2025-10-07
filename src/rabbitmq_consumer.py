import pika
import logging
import json
import base64
from typing import Callable, Optional, Any

logger = logging.getLogger(__name__)


class RabbitMQConsumer:
    def __init__(
        self,
        host: str,
        port: int,
        user: str,
        password: str,
        queue: str,
        vhost: str = "/"
    ):
        self.host = host
        self.port = port
        self.user = user
        self.password = password
        self.queue = queue
        self.vhost = vhost
        self.connection: Optional[pika.BlockingConnection] = None
        self.channel: Optional[Any] = None

    def connect(self):
        credentials = pika.PlainCredentials(self.user, self.password)
        parameters = pika.ConnectionParameters(
            host=self.host,
            port=self.port,
            virtual_host=self.vhost,
            credentials=credentials,
            heartbeat=600,
            blocked_connection_timeout=300
        )
        
        try:
            self.connection = pika.BlockingConnection(parameters)
            self.channel = self.connection.channel()
            self.channel.queue_declare(queue=self.queue, durable=True)
            logger.info(f"Connected to RabbitMQ at {self.host}:{self.port}, queue: {self.queue}")
        except Exception as e:
            logger.error(f"Failed to connect to RabbitMQ: {e}")
            raise

    def consume(self, callback: Callable):
        if not self.channel:
            raise RuntimeError("Not connected to RabbitMQ. Call connect() first.")
        
        def on_message(ch, method, properties, body):
            retry_count = properties.headers.get('x-retry-count', 0) if properties.headers else 0
            max_retries = 3
            
            try:
                message = json.loads(body)
                logger.info(f"Received message: {message.get('job_id', 'unknown')}")
                
                pdf_data = base64.b64decode(message.get('pdf_data', ''))
                
                success = callback(pdf_data, message)
                
                if success:
                    ch.basic_ack(delivery_tag=method.delivery_tag)
                    logger.info(f"Message acknowledged: {message.get('job_id', 'unknown')}")
                else:
                    if retry_count < max_retries:
                        headers = {'x-retry-count': retry_count + 1}
                        ch.basic_publish(
                            exchange='',
                            routing_key=method.routing_key,
                            body=body,
                            properties=pika.BasicProperties(headers=headers, delivery_mode=2)
                        )
                        ch.basic_ack(delivery_tag=method.delivery_tag)
                        logger.warning(f"Message requeued for retry {retry_count + 1}/{max_retries}: {message.get('job_id', 'unknown')}")
                    else:
                        ch.basic_nack(delivery_tag=method.delivery_tag, requeue=False)
                        logger.error(f"Message rejected after {max_retries} retries: {message.get('job_id', 'unknown')}")
                    
            except Exception as e:
                logger.error(f"Error processing message: {e}")
                if retry_count < max_retries:
                    headers = {'x-retry-count': retry_count + 1}
                    ch.basic_publish(
                        exchange='',
                        routing_key=method.routing_key,
                        body=body,
                        properties=pika.BasicProperties(headers=headers, delivery_mode=2)
                    )
                    ch.basic_ack(delivery_tag=method.delivery_tag)
                    logger.warning(f"Message requeued after exception, retry {retry_count + 1}/{max_retries}")
                else:
                    ch.basic_nack(delivery_tag=method.delivery_tag, requeue=False)
                    logger.error(f"Message rejected after {max_retries} retries due to repeated exceptions")
        
        self.channel.basic_qos(prefetch_count=1)
        self.channel.basic_consume(queue=self.queue, on_message_callback=on_message)
        
        logger.info("Starting to consume messages...")
        try:
            self.channel.start_consuming()
        except KeyboardInterrupt:
            logger.info("Consumer interrupted by user")
            self.stop()

    def stop(self):
        if self.channel:
            self.channel.stop_consuming()
        if self.connection:
            self.connection.close()
        logger.info("RabbitMQ consumer stopped")
