from flask_sqlalchemy import SQLAlchemy
from datetime import datetime


db = SQLAlchemy()


class User(db.Model):
    __tablename__ = 'users'

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(150), unique=True, nullable=False)
    password = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False, default='player')
    latitude = db.Column(db.Float)
    longitude = db.Column(db.Float)


class Tournament(db.Model):
    __tablename__ = 'tournaments'

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(150), nullable=False)
    sport = db.Column(db.String(100), nullable=False)
    date = db.Column(db.Date, nullable=False)
    entry_fee = db.Column(db.Float, nullable=False, default=0)
    mode = db.Column(db.String(20), nullable=False)
    latitude = db.Column(db.Float, nullable=False)
    longitude = db.Column(db.Float, nullable=False)
    organizer_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    # NEW FEATURE - DO NOT MODIFY EXISTING CODE
    venue_name = db.Column(db.String(255))
    # NEW FEATURE - DO NOT MODIFY EXISTING CODE
    venue_address = db.Column(db.Text)
    # NEW FEATURE - DO NOT MODIFY EXISTING CODE
    organizer_phone = db.Column(db.String(32))
    # NEW FEATURE - DO NOT MODIFY EXISTING CODE
    organizer_verified = db.Column(db.Boolean, nullable=False, default=False)


class Team(db.Model):
    __tablename__ = 'teams'

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    sport = db.Column(db.String(100), nullable=False)
    skill_level = db.Column(db.String(50))
    latitude = db.Column(db.Float)
    longitude = db.Column(db.Float)
    created_by = db.Column(db.Integer, db.ForeignKey('users.id'))


class Registration(db.Model):
    __tablename__ = 'registrations'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    tournament_id = db.Column(db.Integer, db.ForeignKey('tournaments.id'), nullable=False)
    team_id = db.Column(db.Integer, db.ForeignKey('teams.id'), nullable=True)

    __table_args__ = (
        db.UniqueConstraint('user_id', 'tournament_id', name='uq_user_tournament'),
    )


# NEW FEATURE - DO NOT MODIFY EXISTING CODE
class Comment(db.Model):
    __tablename__ = 'comments'

    id = db.Column(db.Integer, primary_key=True)
    tournament_id = db.Column(db.Integer, db.ForeignKey('tournaments.id'), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    comment_text = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
