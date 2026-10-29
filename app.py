from datetime import datetime
from flask import Flask, render_template

app = Flask(__name__)


@app.route("/")
def home():
    # Sample data until the hardware is integrated.
    return render_template(
        "index.html",
        temperature=34.5,
        activity="Unusual inactivity",
        updated_at=datetime.now().strftime("%d %b %Y, %H:%M:%S"),
        alerts=[
            {
                "message": "High temperature warning",
                "detail": "Simulated example — not a current warning"
            },
            {
                "message": "Unusual flock inactivity",
                "detail": "Simulated example — not a current warning"
            }
        ]
    )


if __name__ == "__main__":
    app.run(debug=True)