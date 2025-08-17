import os
from sendgrid import SendGridAPIClient
from sendgrid.helpers.mail import Mail
from flask import jsonify, make_response, current_app
from http import HTTPStatus


import logging
logger = logging.getLogger(__name__)

def send_email(to, subject, template):
    message = Mail(
        from_email=current_app.config["DEFAULT_SENDER"],
        to_emails=[to],
        subject=subject,
        html_content=template
    )

    try:
        api_key = current_app.config.get("SENDGRID_API_KEY")
        if not api_key:
            logger.error("No SendGrid API key found in configuration")
            return make_response(jsonify({"error": "Email configuration missing"}), HTTPStatus.INTERNAL_SERVER_ERROR)

        sg = SendGridAPIClient(api_key)
        response = sg.send(message)
        logger.info(f"Email sent successfully with status: {response.status_code}")
        return jsonify({"message": "Email sent"}), HTTPStatus.OK
    except Exception as e:
        logger.exception("Error sending email")
        return make_response(jsonify({"error": str(e)}), HTTPStatus.INTERNAL_SERVER_ERROR)