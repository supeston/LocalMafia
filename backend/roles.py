from enum import Enum
class Role(str, Enum):
    CITIZEN = 'Мирный'
    MAFIA = 'Мафия'
    COMMISSAR = 'Комиссар'
    DOCTOR = 'Доктор'
    BAIT = 'Подставной'
class Phase(str, Enum):
    LOBBY = 'Lobby'
    INTRO_STORY = 'Intro_Story'
    ROLE_REVEAL = 'Role_Reveal'
    DAY_DISCUSSION = 'Day_Discussion'
    DAY_VOTING = 'Day_Voting'
    VOTE_REVEAL = 'Vote_Reveal'
    NIGHT = 'Night'
    NIGHT_REPORT = 'Night_Report'
    GAME_OVER = 'Game_Over'
ROLE_DISTRIBUTION = {4: [Role.MAFIA, Role.COMMISSAR, Role.DOCTOR, Role.CITIZEN], 5: [Role.MAFIA, Role.COMMISSAR, Role.DOCTOR, Role.CITIZEN, Role.CITIZEN], 6: [Role.MAFIA, Role.COMMISSAR, Role.DOCTOR, Role.CITIZEN, Role.CITIZEN, Role.CITIZEN], 7: [Role.MAFIA, Role.MAFIA, Role.COMMISSAR, Role.DOCTOR, Role.CITIZEN, Role.CITIZEN, Role.CITIZEN], 8: [Role.MAFIA, Role.MAFIA, Role.COMMISSAR, Role.DOCTOR, Role.CITIZEN, Role.CITIZEN, Role.CITIZEN, Role.BAIT]}