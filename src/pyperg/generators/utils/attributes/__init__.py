"""Reading attributes: the meaning backends agree to give some `>` names.

Every function takes plain `Attributes` (a name to the attribute items written
for it, read as words through `AttributeItems.texts`) and, where a message has to point at something,
the name of whatever carries them. Nothing
here asks where the attributes came from, so a resolved production's
(`production.attributes, production.name`) and a `d` line read as written
(`collect_attributes(source), source.name`) are read the same way.

    settings  a file's or a target's own attributes, as a backend's settings
    styles    `style(…)`: what a match looks like
    classes   `class(…)`, `autoclass`: what a match is
    streams   `store(…)`, `push(…)`: where a match goes
"""
