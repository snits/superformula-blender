# Superformula for Blender

Adds superformula shapes whose sliders stay live, including after you join them to, or cut them
from, other objects. Needs Blender 5.3 or newer.

![Superformula shapes joined into swamp beasts](examples/swamp-beasts/swamp-beasts.png)

**Install:** download `superformula-0.4.0.zip` from the
[latest release](https://github.com/snits/superformula-blender/releases/latest) and drag it into the
Blender window, or use Edit > Preferences > Get Extensions > arrow menu > Install from Disk.

To build the zip yourself, run this in a copy of the repository:

    blender --command extension build --source-dir superformula

**Use:**
1. In the 3D view, choose Add > Mesh > Superformula, or press N and open the Superformula tab.
2. Change the sliders. "Around" is the outline from above, "Profile" is the outline from the side.
   Lobes sets how many bumps, and Fill sets how pinched or full they are. The padlock beside
   Fill makes n1, n2 and n3 move as one, which goes from pointed through round to boxy. Closing it
   sets all three to Fill's value, and opening it leaves the shape as it is.
3. Select one or more parts, then Shift-click the main object last, and press Join, Cut or Overlap.
   Parts become wireframes that move with the main object. Click one to get its sliders back.
   Each part sticks to the shape it sits on, so feet, eyes and spines stay attached when you
   change that shape's sliders. Moving a part by hand gives it a new spot.
4. For legs, arms and horns, press Draw Limb, click where the limb starts, then where it ends.
   Taper narrows one end. Bend arches it while both ends stay put.
5. Press Convert to Plain Mesh when you want to sculpt or edit points. This ends the live sliders.

![The eight starting shapes](images/presets.png)

**From a script:** see the top of `superformula/__init__.py`. `examples/crab/crab.py` is a complete
example, and `examples/swamp-beasts` builds many creatures from one script by changing numbers.

**Creatures from 0.2.0:** their parts don't stick until you ask. Select all the parts, Shift-click
the body last, and press Stick to Surface. The X next to "Stuck to" turns it off for one part.

**Limits:** Sticking moves parts but doesn't turn them, and it doesn't keep feet on the ground.
It doesn't follow sliders that are animated with keyframes. Profile is always the same above and below the middle. Joins are hard seams, with no
blending. Shapes are stretched to fit Size, so the formula's own width-to-height ratio is not kept.

**Tests:** `pip install bpy==5.3.1 pytest numpy`, then `python -m pytest tests`.

**Changes in 0.4.0:** a padlock on each outline that makes its three exponents move as one. Loading a
preset opens the padlocks. Shapes made with older versions still work but have no padlock.

**Changes in 0.3.0:** joined parts stay attached when sliders change, and a Stick to Surface button.

**Changes in 0.2.0:**
- Draw Limb, and Taper, Bend and Grow from Start sliders.
- Scripts can call `add`, `place`, `combine`, `separate` and `pieces` directly.
- Bad slider names and out-of-range values from scripts now raise errors.
- Joins are shaded crisply, and Join warns when the result is in more than one piece.
- Joining many parts at once is much faster.
- Files made with 0.1.0 still open and work, but their old shapes don't get the new sliders.

**Credits:** the superformula is by Johan Gielis ("A generic geometric transformation that unifies a
wide range of natural and abstract shapes", American Journal of Botany, 2003). Joining and cutting
use Blender's Boolean modifiers.

**License:** Copyright (C) 2026 Jerry Snitselaar. GPL-3.0-or-later: you can use, change and share this
under version 3 of the GNU General Public License or any later version. See [LICENSE](LICENSE).
