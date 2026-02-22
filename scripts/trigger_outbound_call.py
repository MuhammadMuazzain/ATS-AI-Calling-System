#!/usr/bin/env python3
"""
Example: Trigger an outbound call via Twilio that connects to our WebSocket.
Requires: TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, a TwiML App with Voice URL = wss://<BASE_URL>/api/voice/stream,
and a phone number to call.

Usage:
  python scripts/trigger_outbound_call.py +15551234567 "Jane Doe" --candidate-id 123
"""

import argparse
import os
from twilio.rest import Client


def main():
    parser = argparse.ArgumentParser(description="Trigger outbound call to AI stream")
    parser.add_argument("to_number", help="E.164 number to call")
    parser.add_argument("candidate_name", nargs="?", default="Candidate", help="Candidate name for custom params")
    parser.add_argument("--candidate-id", default="", help="Candidate ID")
    parser.add_argument("--from-number", default=os.environ.get("TWILIO_FROM_NUMBER"), help="Twilio from number")
    args = parser.parse_args()

    sid = os.environ.get("TWILIO_ACCOUNT_SID")
    token = os.environ.get("TWILIO_AUTH_TOKEN")
    base_url = os.environ.get("BASE_URL", "https://your-ngrok-or-domain.com").rstrip("/")
    ws_url = f"{base_url.replace('https', 'wss')}/api/voice/stream"

    if not sid or not token:
        print("Set TWILIO_ACCOUNT_SID and TWILIO_AUTH_TOKEN")
        return 1
    if not args.from_number:
        print("Set TWILIO_FROM_NUMBER or pass --from-number")
        return 1

    client = Client(sid, token)

    twiml = (
        f'<Response><Connect><Stream url="{ws_url}">'
        f'<Parameter name="candidateName" value="{args.candidate_name}" />'
        f'<Parameter name="candidateId" value="{args.candidate_id}" />'
        f'<Parameter name="candidatePhone" value="{args.to_number}" /></Stream></Connect></Response>'
    )
    call = client.calls.create(
        to=args.to_number,
        from_=args.from_number,
        twiml=twiml,
    )

    print(f"Call SID: {call.sid}")
    return 0


if __name__ == "__main__":
    exit(main())
