from app import create_app, db
from app.models import Team, Player, Match

app = create_app()

@app.shell_context_processor
def make_shell_context():
    return {
        'db': db,
        'Team': Team,
        'Player': Player,
        'Match': Match
    }

if __name__ == '__main__':
    app.run(debug=True)