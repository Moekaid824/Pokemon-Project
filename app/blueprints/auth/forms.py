from flask_wtf import FlaskForm
from wtforms import EmailField, PasswordField, SubmitField, StringField, SelectField
from wtforms.validators import DataRequired, EqualTo

# FORMS SECTION
class PokemonForm(FlaskForm):
    name = StringField('Pokemon Name:', validators=[DataRequired()])
    submit_btn = SubmitField('Submit')

class LoginForm(FlaskForm):
    email = EmailField('Email:', validators=[DataRequired()])
    password = PasswordField('Password:', validators=[DataRequired()])
    submit_btn = SubmitField('Login')

class RegisterForm(FlaskForm):
    first_name = StringField('First Name:', validators=[DataRequired()])
    last_name = StringField('Last Name:', validators=[DataRequired()])
    email = EmailField('Email:', validators=[DataRequired()])
    password = PasswordField('Password: ', validators=[DataRequired()])
    confirm_password = PasswordField('Confirm Password: ', validators=[DataRequired(), EqualTo('password')])
    submit_btn = SubmitField('Register')

class EditProfileForm(FlaskForm):
    avatar = SelectField("Trainer picture", choices=[(icon, icon + " " + label) for icon, label in zip("🦊🐼🦁🐯🐺🐙🐸🦉", ["Fox", "Panda", "Lion", "Tiger", "Wolf", "Octopus", "Frog", "Owl"])])
    first_name = StringField('First Name:', validators=[DataRequired()])
    last_name = StringField('Last Name:', validators=[DataRequired()])
    email = EmailField('Email:', validators=[DataRequired()])
    submit_btn = SubmitField('Update')

class BattleForm(FlaskForm):
    defender_id = SelectField('Opponent', coerce=int, validators=[DataRequired()])
    submit_btn = SubmitField('Battle')
