"""Local account progression, independent from run coins and save slots."""

from copy import deepcopy
from dataclasses import asdict, dataclass, field
from .persistence import _read_json, _write_json
from .tower_catalog import TOWER_SPECS

PROFILE_PATH = "rogue_td_profile.json"
LOADOUT_LIMIT = 4
STARTER_TOWERS = ("arrow", "cannon")
TOWER_COSTS = {"arrow": 0, "cannon": 0, "frost": 1, "poison": 2,
               "storm": 3, "chain": 4, "sniper": 5,
               "mint": 2, "beacon": 3, "ballista": 3}


@dataclass
class AccountProfile:
    currency: int = 0
    unlocked: list[str] = field(default_factory=lambda: list(STARTER_TOWERS))
    loadout: list[str] = field(default_factory=lambda: list(STARTER_TOWERS))
    # A saved run may be replayed, but each boss wave is credited only once.
    boss_claims: dict[str, list[int]] = field(default_factory=dict)


def valid_loadout(keys, unlocked):
    return (isinstance(keys, list) and 1 <= len(keys) <= LOADOUT_LIMIT
            and len(set(keys)) == len(keys) and set(keys).issubset(unlocked)
            and all(key in TOWER_SPECS for key in keys)
            and any(TOWER_SPECS[key].role == "attack" for key in keys))


def validate_profile(profile):
    if type(profile.currency) is not int or profile.currency < 0:
        raise ValueError("Invalid boss currency")
    if (not isinstance(profile.unlocked, list)
            or len(set(profile.unlocked)) != len(profile.unlocked)
            or not set(STARTER_TOWERS).issubset(profile.unlocked)
            or not set(profile.unlocked).issubset(TOWER_COSTS)):
        raise ValueError("Invalid unlocked towers")
    if not valid_loadout(profile.loadout, profile.unlocked):
        raise ValueError("Invalid loadout")
    if not isinstance(profile.boss_claims, dict):
        raise ValueError("Invalid boss claims")
    for run_id, waves in profile.boss_claims.items():
        if (not isinstance(run_id, str) or not run_id
                or not isinstance(waves, list)
                or any(type(wave) is not int or wave < 5 or wave % 5 for wave in waves)
                or len(set(waves)) != len(waves)):
            raise ValueError("Invalid boss claim")


class AccountMixin:
    def load_profile(self):
        self.profile_read_only = False
        try:
            data = _read_json(PROFILE_PATH)
            if data["schema"] != 1:
                raise ValueError("Unsupported profile")
            profile = AccountProfile(**data["profile"])
            validate_profile(profile)
            self.profile = profile
        except FileNotFoundError:
            self.profile = AccountProfile()
        except (OSError, ValueError, TypeError, KeyError, AttributeError):
            self.profile = AccountProfile()
            self.profile_read_only = True
            self.log("Profile unreadable; original file retained. Progression disabled.")

    def commit_profile(self, profile):
        if self.profile_read_only or self.debug:
            self.log("Profile progression unavailable in this session.")
            return False
        try:
            validate_profile(profile)
            _write_json(PROFILE_PATH, {"schema": 1, "profile": asdict(profile)})
        except (OSError, ValueError, TypeError):
            self.log("Profile save failed; no currency or unlock changes applied.")
            return False
        self.profile = profile
        return True

    def purchase_tower(self, key):
        if key not in TOWER_COSTS or key in self.profile.unlocked:
            return False
        cost = TOWER_COSTS[key]
        if self.profile.currency < cost:
            self.log(f"Need {cost} boss tokens to unlock {self.specs[key].name}.")
            return False
        profile = deepcopy(self.profile)
        profile.currency -= cost
        profile.unlocked.append(key)
        if not self.commit_profile(profile):
            return False
        self.log(f"Unlocked {self.specs[key].name} permanently.")
        return True

    def save_loadout(self, keys):
        profile = deepcopy(self.profile)
        profile.loadout = list(keys)
        if self.debug:
            # Debug runs can use unlocked equipment without writing the profile.
            try:
                validate_profile(profile)
            except ValueError:
                return False
            self.profile = profile
            return True
        return self.commit_profile(profile)

    def award_boss_currency(self):
        """Pay only after a defeated boss's entire wave has resolved."""
        run = self.run
        if (not run.boss_defeated or not self.wave_ready_to_finish()
                or not run.ranked or self.debug or not run.run_id
                or run.legacy_loadout or run.wave < 5 or run.wave % 5):
            return 0
        claimed = self.profile.boss_claims.get(run.run_id, [])
        if run.wave in claimed:
            return 0
        amount = run.wave // 5
        profile = deepcopy(self.profile)
        profile.currency += amount
        profile.boss_claims.setdefault(run.run_id, []).append(run.wave)
        if not self.commit_profile(profile):
            return 0
        self.log(f"Boss wave cleared! +{amount} boss token{'s' if amount != 1 else ''}.")
        return amount
