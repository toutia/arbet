import redis
import json
import time
import threading

# Initialize Redis connection
r = redis.Redis(host="localhost", port=6379, db=0)


def subscribe_to_channel():
    pubsub = r.pubsub()
    pubsub.subscribe("page_descriptions")  # Subscribe to the channel 'my_channel'

    print("Subscribed to channel. Waiting for messages...")
    for message in pubsub.listen():
        if message["type"] == "message":
            print(f"Received message: {message['data'].decode('utf-8')}")


# Simulate running the analysis process for different pages
def main():

    # Publish description to the Redis channel for TTS

    # Run subscription in a separate thread
    thread = threading.Thread(target=subscribe_to_channel)
    thread.start()
    r.publish("page_descriptions", "hello")
    print("published")


if __name__ == "__main__":
    main()
