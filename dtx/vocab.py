"""Game vocabulary: names and terms that help the speech model spell a game's words correctly.

Nothing is used unless the user picks a game. The words are English, so they only
matter when the subtitle comes out of English speech or is translated into English.
"""

# name shown in the list -> the words (about 150 at most: the speech model reads only that many)
PRESETS = {
    "Hunt: Showdown": (
        "Hunt: Showdown, bounty, extraction, compound, boss lair, banish, clue, Butcher, Spider, "
        "Assassin, Scrapbeak, Rotjaw, Hellborn, Ursa Mortis, Meathead, Immolator, Hive, Armored, Grunt. "
        "Traits: Mithridatist, Whispersmith, Bulletgrubber, Packmule, Salveskin, Kiteskin, Hornskin, "
        "Blademancer, Beastface, Scopesmith, Necromancer, Quartermaster, Levering, Fanning, Bulwark, "
        "Greyhound, Lightfoot, Surefoot, Poltergeist, Magpie, Vulture, Serpent, Ghoul, Conduit, "
        "Catalyst, Physician, Dauntless, Martialist, Bloodless, Frontiersman, Gator Legs, Death Cheat, "
        "Corpse Seer, Blade Seer, Pitcher, Berserker, Assailant, Vigilant, Resilience, Relentless"),
}


def preset_of(hints):
    """Which choice the current words correspond to: '' (none), a preset name, or 'custom'."""
    hints = (hints or "").strip()
    if not hints:
        return ""
    for name, words in PRESETS.items():
        if hints == words:
            return name
    return "custom"
