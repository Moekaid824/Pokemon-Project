from flask_wtf import FlaskForm
from wtforms import EmailField, PasswordField, SubmitField, StringField, RadioField, SelectField
from app.avatars import PORTRAITS
from wtforms.validators import DataRequired, EqualTo, Length

# FORMS SECTION
class PokemonForm(FlaskForm):
    name = StringField('Pokemon Name:', validators=[DataRequired()])
    submit_btn = SubmitField('Submit')

class LoginForm(FlaskForm):
    email = EmailField('Email:', validators=[DataRequired()])
    password = PasswordField('Password:', validators=[DataRequired()])
    submit_btn = SubmitField('Login')

class RegisterForm(FlaskForm):
    first_name = StringField('First Name:', validators=[DataRequired(), Length(max=40)])
    last_name = StringField('Last Name:', validators=[DataRequired(), Length(max=40)])
    email = EmailField('Email:', validators=[DataRequired()])
    password = PasswordField('Password: ', validators=[DataRequired(), Length(min=8, max=128)])
    confirm_password = PasswordField('Confirm Password: ', validators=[DataRequired(), EqualTo('password')])
    submit_btn = SubmitField('Register')

class EditProfileForm(FlaskForm):
    avatar = RadioField("Trainer picture", choices=[(name, name.title()) for name in PORTRAITS])
    first_name = StringField('First Name:', validators=[DataRequired(), Length(max=40)])
    last_name = StringField('Last Name:', validators=[DataRequired(), Length(max=40)])
    email = EmailField('Email:', validators=[DataRequired()])
    submit_btn = SubmitField('Update')

class BattleForm(FlaskForm):
    defender_id = SelectField('Opponent', coerce=int, validators=[DataRequired()])
    submit_btn = SubmitField('Battle')
