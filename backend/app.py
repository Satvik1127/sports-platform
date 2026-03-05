from datetime import datetime

from flask import Flask, request, jsonify
from flask_jwt_extended import JWTManager, create_access_token, jwt_required, get_jwt_identity
from flask_cors import CORS
from werkzeug.security import generate_password_hash, check_password_hash
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from models import db, User, Tournament, Team, Registration, Comment
from config import Config
from utils import haversine

app = Flask(__name__)
app.config.from_object(Config)

db.init_app(app)
jwt = JWTManager(app)
CORS(app)


# NEW FEATURE - DO NOT MODIFY EXISTING CODE
def run_safe_schema_updates():
    columns_to_add = [
        ("venue_name", "VARCHAR(255) NULL"),
        ("venue_address", "TEXT NULL"),
        ("organizer_phone", "VARCHAR(32) NULL"),
        ("organizer_verified", "BOOLEAN NOT NULL DEFAULT 0"),
    ]

    for column_name, ddl in columns_to_add:
        exists = db.session.execute(
            text(
                """
                SELECT COUNT(*)
                FROM information_schema.COLUMNS
                WHERE TABLE_SCHEMA = DATABASE()
                  AND TABLE_NAME = :table_name
                  AND COLUMN_NAME = :column_name
                """
            ),
            {"table_name": "tournaments", "column_name": column_name},
        ).scalar()

        if not exists:
            db.session.execute(text(f"ALTER TABLE tournaments ADD COLUMN {column_name} {ddl}"))

    db.session.commit()


# NEW FEATURE - DO NOT MODIFY EXISTING CODE
def ensure_comments_table():
    db.session.execute(
        text(
            """
            CREATE TABLE IF NOT EXISTS comments (
                id INT AUTO_INCREMENT PRIMARY KEY,
                tournament_id INT NOT NULL,
                user_id INT NOT NULL,
                comment_text TEXT NOT NULL,
                created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                INDEX ix_comments_tournament_id (tournament_id),
                INDEX ix_comments_user_id (user_id),
                CONSTRAINT fk_comments_tournament FOREIGN KEY (tournament_id) REFERENCES tournaments(id),
                CONSTRAINT fk_comments_user FOREIGN KEY (user_id) REFERENCES users(id)
            ) ENGINE=InnoDB
            """
        )
    )
    db.session.commit()


# NEW FEATURE - DO NOT MODIFY EXISTING CODE
def ensure_comments_table_healthy():
    ensure_comments_table()
    try:
        db.session.execute(text("SELECT 1 FROM comments LIMIT 1"))
    except SQLAlchemyError as exc:
        db.session.rollback()
        error_text = str(exc).lower()
        if "doesn't exist in engine" in error_text or "1932" in error_text:
            db.session.execute(text("DROP TABLE IF EXISTS comments"))
            db.session.commit()
            ensure_comments_table()
            return
        raise


# NEW FEATURE - DO NOT MODIFY EXISTING CODE
def seed_new_feature_sample_data():
    organizer_email = 'sample.organizer@sports.local'
    organizer = User.query.filter_by(email=organizer_email).first()
    if not organizer:
        organizer = User(
            name='Sample Organizer',
            email=organizer_email,
            password=generate_password_hash('sample1234'),
            role='organizer',
            latitude=19.0760,
            longitude=72.8777,
        )
        db.session.add(organizer)
        db.session.flush()

    sample_map = {
        'Basketball Championship': {
            'venue_name': 'Downtown Indoor Arena',
            'venue_address': '42 City Center Plaza, Manhattan, New York, NY 10001',
            'organizer_phone': '+1-555-0101',
            'organizer_verified': True,
        },
        'Soccer Open Cup': {
            'venue_name': 'Midtown Turf Ground',
            'venue_address': '78 8th Avenue, Midtown, New York, NY 10018',
            'organizer_phone': '+1-555-0102',
            'organizer_verified': True,
        },
        'Mumbai Football Cup': {
            'venue_name': 'Shivaji Sports Complex',
            'venue_address': 'Senapati Bapat Marg, Dadar West, Mumbai, Maharashtra 400028',
            'organizer_phone': '+91-90000-11111',
            'organizer_verified': True,
        },
    }

    tournaments = Tournament.query.all()
    for tournament in tournaments:
        sample = sample_map.get(tournament.name, None)
        if sample:
            if not tournament.venue_name:
                tournament.venue_name = sample['venue_name']
            if not tournament.venue_address:
                tournament.venue_address = sample['venue_address']
            if not tournament.organizer_phone:
                tournament.organizer_phone = sample['organizer_phone']
            if not tournament.organizer_verified:
                tournament.organizer_verified = sample['organizer_verified']
        else:
            if not tournament.venue_name:
                tournament.venue_name = f'{tournament.name} Main Venue'
            if not tournament.venue_address:
                tournament.venue_address = 'Venue address to be announced by organizer'
            if not tournament.organizer_phone:
                tournament.organizer_phone = '+1-555-0199'

        if not tournament.organizer_id:
            tournament.organizer_id = organizer.id

    db.session.commit()


with app.app_context():
    # NEW FEATURE - DO NOT MODIFY EXISTING CODE
    User.__table__.create(bind=db.engine, checkfirst=True)
    Tournament.__table__.create(bind=db.engine, checkfirst=True)
    Team.__table__.create(bind=db.engine, checkfirst=True)
    Registration.__table__.create(bind=db.engine, checkfirst=True)
    # NEW FEATURE - DO NOT MODIFY EXISTING CODE
    run_safe_schema_updates()
    # NEW FEATURE - DO NOT MODIFY EXISTING CODE
    try:
        ensure_comments_table_healthy()
    except SQLAlchemyError:
        db.session.rollback()
    # NEW FEATURE - DO NOT MODIFY EXISTING CODE
    seed_new_feature_sample_data()


def json_error(message, code=400):
    return jsonify({'error': message}), code


def user_to_public(user):
    return {
        'id': user.id,
        'name': user.name,
        'email': user.email,
        'role': user.role,
        'latitude': user.latitude,
        'longitude': user.longitude,
    }


def parse_float(value, field):
    try:
        return float(value)
    except (TypeError, ValueError):
        raise ValueError(f'Invalid {field}')


# NEW FEATURE - DO NOT MODIFY EXISTING CODE
def tournament_to_detail_payload(tournament):
    organizer = User.query.get(tournament.organizer_id) if tournament.organizer_id else None
    return {
        'id': tournament.id,
        'name': tournament.name,
        'sport': tournament.sport,
        'date': tournament.date.isoformat(),
        'entry_fee': float(tournament.entry_fee),
        'mode': tournament.mode,
        'latitude': tournament.latitude,
        'longitude': tournament.longitude,
        'venue_name': tournament.venue_name or tournament.name,
        'venue_address': tournament.venue_address or 'Address not provided',
        'organizer': {
            'id': organizer.id if organizer else None,
            'name': organizer.name if organizer else 'Unknown organizer',
            'email': organizer.email if organizer else None,
        },
    }


@app.route('/health', methods=['GET'])
def health():
    return jsonify({'status': 'ok'})


@app.route('/register', methods=['POST'])
def register():
    data = request.get_json(silent=True) or {}

    name = (data.get('name') or '').strip()
    email = (data.get('email') or '').strip().lower()
    password = data.get('password') or ''
    role = (data.get('role') or 'player').strip().lower()

    if not name or not email or not password:
        return json_error('name, email and password are required')

    if role not in ['player', 'organizer']:
        return json_error('role must be player or organizer')

    if User.query.filter_by(email=email).first():
        return json_error('Email already registered', 409)

    latitude = data.get('latitude')
    longitude = data.get('longitude')

    if latitude is not None:
        latitude = parse_float(latitude, 'latitude')
    if longitude is not None:
        longitude = parse_float(longitude, 'longitude')

    user = User(
        name=name,
        email=email,
        password=generate_password_hash(password),
        role=role,
        latitude=latitude,
        longitude=longitude,
    )

    db.session.add(user)
    db.session.commit()

    return jsonify({'message': 'User created'}), 201


@app.route('/login', methods=['POST'])
def login():
    data = request.get_json(silent=True) or {}
    email = (data.get('email') or '').strip().lower()
    password = data.get('password') or ''

    user = User.query.filter_by(email=email).first()
    if not user or not check_password_hash(user.password, password):
        return json_error('Invalid credentials', 401)

    token = create_access_token(identity=str(user.id))
    return jsonify({'access_token': token, 'user': user_to_public(user)})


@app.route('/me', methods=['GET'])
@jwt_required()
def me():
    user_id = int(get_jwt_identity())
    user = User.query.get(user_id)
    if not user:
        return json_error('User not found', 404)
    return jsonify(user_to_public(user))


@app.route('/init-data', methods=['POST'])
def init_data():
    samples = [
        {
            'name': 'Basketball Championship',
            'sport': 'Basketball',
            'date': datetime.strptime('2026-03-20', '%Y-%m-%d').date(),
            'entry_fee': 50.0,
            'mode': 'team',
            'latitude': 40.7128,
            'longitude': -74.0060,
        },
        {
            'name': 'Soccer Open Cup',
            'sport': 'Soccer',
            'date': datetime.strptime('2026-03-25', '%Y-%m-%d').date(),
            'entry_fee': 30.0,
            'mode': 'team',
            'latitude': 40.7580,
            'longitude': -73.9855,
        },
        {
            'name': 'Mumbai Football Cup',
            'sport': 'Football',
            'date': datetime.strptime('2026-03-10', '%Y-%m-%d').date(),
            'entry_fee': 500.0,
            'mode': 'team',
            'latitude': 19.0760,
            'longitude': 72.8777,
        },
    ]

    created = 0
    for sample in samples:
        if Tournament.query.filter_by(name=sample['name'], date=sample['date']).first():
            continue
        db.session.add(Tournament(**sample))
        created += 1

    db.session.commit()
    return jsonify({'message': 'Sample data processed', 'created': created}), 201


@app.route('/tournaments', methods=['GET'])
def get_tournaments():
    lat = request.args.get('lat')
    lng = request.args.get('lng')
    radius = request.args.get('radius', 50)
    sport = (request.args.get('sport') or '').strip().lower()

    try:
        radius = float(radius)
    except (TypeError, ValueError):
        return json_error('Invalid radius')

    if radius <= 0:
        return json_error('radius must be greater than 0')

    has_location = lat is not None and lng is not None
    if has_location:
        try:
            lat = float(lat)
            lng = float(lng)
        except ValueError:
            return json_error('Invalid lat/lng')

    tournaments = Tournament.query.order_by(Tournament.date.asc()).all()
    results = []

    for tournament in tournaments:
        if sport and tournament.sport.lower() != sport:
            continue

        distance = None
        if has_location:
            distance = haversine(lat, lng, tournament.latitude, tournament.longitude)
            if distance > radius:
                continue

        results.append(
            {
                'id': tournament.id,
                'name': tournament.name,
                'sport': tournament.sport,
                'distance': round(distance, 2) if distance is not None else None,
                'date': tournament.date.isoformat(),
                'entry_fee': float(tournament.entry_fee),
                'mode': tournament.mode,
                'latitude': tournament.latitude,
                'longitude': tournament.longitude,
            }
        )

    return jsonify(results)


@app.route('/tournaments', methods=['POST'])
@jwt_required()
def create_tournament():
    user_id = int(get_jwt_identity())
    organizer = User.query.get(user_id)
    if not organizer:
        return json_error('User not found', 404)

    if organizer.role != 'organizer':
        return json_error('Only organizer can create tournaments', 403)

    data = request.get_json(silent=True) or {}

    try:
        tournament = Tournament(
            name=(data.get('name') or '').strip(),
            sport=(data.get('sport') or '').strip(),
            date=datetime.strptime(data.get('date', ''), '%Y-%m-%d').date(),
            entry_fee=float(data.get('entry_fee', 0)),
            mode=(data.get('mode') or '').strip().lower(),
            latitude=float(data.get('latitude')),
            longitude=float(data.get('longitude')),
            organizer_id=organizer.id,
            # NEW FEATURE - DO NOT MODIFY EXISTING CODE
            venue_name=(data.get('venue_name') or '').strip() or None,
            # NEW FEATURE - DO NOT MODIFY EXISTING CODE
            venue_address=(data.get('venue_address') or '').strip() or None,
            # NEW FEATURE - DO NOT MODIFY EXISTING CODE
            organizer_phone=(data.get('organizer_phone') or '').strip() or None,
            # NEW FEATURE - DO NOT MODIFY EXISTING CODE
            organizer_verified=bool(data.get('organizer_verified', False)),
        )
    except ValueError:
        return json_error('Invalid tournament payload')

    if not tournament.name or not tournament.sport:
        return json_error('name and sport are required')

    if tournament.mode not in ['individual', 'team']:
        return json_error('mode must be individual or team')

    db.session.add(tournament)
    db.session.commit()

    return jsonify({'message': 'Tournament created', 'id': tournament.id}), 201


# NEW FEATURE - DO NOT MODIFY EXISTING CODE
@app.route('/tournament/<int:tournament_id>', methods=['GET'])
def get_tournament_details(tournament_id):
    tournament = Tournament.query.get(tournament_id)
    if not tournament:
        return json_error('Tournament not found', 404)
    return jsonify(tournament_to_detail_payload(tournament))


# NEW FEATURE - DO NOT MODIFY EXISTING CODE
@app.route('/tournament/<int:tournament_id>/organizer-contact', methods=['GET'])
@jwt_required()
def get_organizer_contact(tournament_id):
    tournament = Tournament.query.get(tournament_id)
    if not tournament:
        return json_error('Tournament not found', 404)

    organizer = User.query.get(tournament.organizer_id) if tournament.organizer_id else None
    organizer_name = organizer.name if organizer else 'Unknown organizer'
    organizer_email = organizer.email if organizer else 'Not available'

    return jsonify(
        {
            'organizer_name': organizer_name,
            'phone': tournament.organizer_phone or 'Not provided',
            'email': organizer_email,
            'verified': bool(tournament.organizer_verified),
        }
    )


# NEW FEATURE - DO NOT MODIFY EXISTING CODE
@app.route('/tournament/<int:tournament_id>/comments', methods=['GET'])
def get_tournament_comments(tournament_id):
    ensure_comments_table_healthy()

    tournament = Tournament.query.get(tournament_id)
    if not tournament:
        return json_error('Tournament not found', 404)

    comment_rows = (
        db.session.query(Comment, User)
        .join(User, User.id == Comment.user_id)
        .filter(Comment.tournament_id == tournament_id)
        .order_by(Comment.created_at.desc())
        .all()
    )

    return jsonify(
        [
            {
                'id': comment.id,
                'tournament_id': comment.tournament_id,
                'user_id': user.id,
                'user_name': user.name,
                'comment_text': comment.comment_text,
                'created_at': comment.created_at.isoformat(),
            }
            for comment, user in comment_rows
        ]
    )


# NEW FEATURE - DO NOT MODIFY EXISTING CODE
@app.route('/tournament/<int:tournament_id>/comments', methods=['POST'])
@jwt_required()
def post_tournament_comment(tournament_id):
    ensure_comments_table_healthy()

    user_id = int(get_jwt_identity())
    user = User.query.get(user_id)
    if not user:
        return json_error('User not found', 404)

    tournament = Tournament.query.get(tournament_id)
    if not tournament:
        return json_error('Tournament not found', 404)

    data = request.get_json(silent=True) or {}
    comment_text = (data.get('comment_text') or '').strip()
    if not comment_text:
        return json_error('comment_text is required')

    new_comment = Comment(
        tournament_id=tournament_id,
        user_id=user_id,
        comment_text=comment_text,
    )

    db.session.add(new_comment)
    db.session.commit()

    return jsonify({'message': 'Comment added', 'comment_id': new_comment.id}), 201


@app.route('/tournaments/<int:tournament_id>/register', methods=['POST'])
@jwt_required()
def register_tournament(tournament_id):
    user_id = int(get_jwt_identity())

    if not User.query.get(user_id):
        return json_error('User not found', 404)

    tournament = Tournament.query.get(tournament_id)
    if not tournament:
        return json_error('Tournament not found', 404)

    existing = Registration.query.filter_by(user_id=user_id, tournament_id=tournament_id).first()
    if existing:
        return json_error('Already registered for this tournament', 409)

    data = request.get_json(silent=True) or {}
    team_id = data.get('team_id')

    registration = Registration(
        user_id=user_id,
        tournament_id=tournament_id,
        team_id=team_id,
    )

    db.session.add(registration)
    db.session.commit()

    return jsonify({'message': 'Registration successful'}), 201


@app.route('/organizer/registrations', methods=['GET'])
@jwt_required()
def organizer_registrations():
    user_id = int(get_jwt_identity())
    organizer = User.query.get(user_id)
    if not organizer:
        return json_error('User not found', 404)

    if organizer.role != 'organizer':
        return json_error('Only organizer can view this data', 403)

    entries = (
        db.session.query(Registration, Tournament, User)
        .join(Tournament, Tournament.id == Registration.tournament_id)
        .join(User, User.id == Registration.user_id)
        .filter(Tournament.organizer_id == user_id)
        .order_by(Tournament.date.asc(), Registration.id.asc())
        .all()
    )

    grouped = {}
    for registration, tournament, player in entries:
        if tournament.id not in grouped:
            grouped[tournament.id] = {
                'tournament_id': tournament.id,
                'name': tournament.name,
                'sport': tournament.sport,
                'mode': tournament.mode,
                'date': tournament.date.isoformat(),
                'registrations': [],
            }

        grouped[tournament.id]['registrations'].append(
            {
                'registration_id': registration.id,
                'user_id': player.id,
                'user_name': player.name,
                'user_email': player.email,
                'team_id': registration.team_id,
            }
        )

    return jsonify(list(grouped.values()))


@app.route('/my-registrations', methods=['GET'])
@jwt_required()
def my_registrations():
    user_id = int(get_jwt_identity())

    entries = (
        db.session.query(Registration, Tournament)
        .join(Tournament, Tournament.id == Registration.tournament_id)
        .filter(Registration.user_id == user_id)
        .order_by(Tournament.date.asc())
        .all()
    )

    results = []
    for registration, tournament in entries:
        results.append(
            {
                'registration_id': registration.id,
                'tournament_id': tournament.id,
                'name': tournament.name,
                'sport': tournament.sport,
                'date': tournament.date.isoformat(),
                'entry_fee': float(tournament.entry_fee),
                'mode': tournament.mode,
            }
        )

    return jsonify(results)


if __name__ == '__main__':
    app.run(debug=True)
