#!/bin/bash
# Runs on a cloud runner: Blender, people plugin and CC0 assets into the places blender/*.py expects. Cached by the workflow.
set -euo pipefail
curl -fL --retry 5 --retry-all-errors -sS -o /tmp/b.tar.xz https://download.blender.org/release/Blender5.2/blender-5.2.3-linux-x64.tar.xz
mkdir -p blender-app blender/assets/ph; tar xJf /tmp/b.tar.xz -C blender-app --strip-components 1
curl -fL --retry 5 -sS -o /tmp/mpfb.zip https://extensions.blender.org/download/sha256:c075b3e9b94b8e5556a5f03f4653602d02ea306de08126e8f55ed6dee28a2dad/add-on-mpfb-v2.0.18.zip
curl -fL --retry 5 -sS -o /tmp/sys.zip https://files.makehumancommunity.org/asset_packs/makehuman_system_assets/makehuman_system_assets_cc0.zip \
 || curl -fL --retry 5 -sS -o /tmp/sys.zip https://files2.makehumancommunity.org/asset_packs/makehuman_system_assets/makehuman_system_assets_cc0.zip
sha256sum -c - <<S
c075b3e9b94b8e5556a5f03f4653602d02ea306de08126e8f55ed6dee28a2dad  /tmp/mpfb.zip
b542127a8e25547c7c29c19f2d1d2adb9a664c80396ecd694095dbc8028a0107  /tmp/sys.zip
S
export BLENDER_USER_RESOURCES=$PWD/blender/assets/mpfb/user; mkdir -p "$BLENDER_USER_RESOURCES"
sudo apt-get update -qq >/dev/null; sudo apt-get install -y -qq libxi6 libxxf86vm1 libxfixes3 libxrender1 libgl1 libegl1 libxkbcommon0 libsm6 libice6 >/dev/null
blender-app/blender --command extension install-file -r user_default -e /tmp/mpfb.zip
D=$BLENDER_USER_RESOURCES/extensions/.user/user_default/mpfb/data; mkdir -p "$D"; unzip -qo /tmp/sys.zip -d "$D"; ls "$D"
P="python3 scripts/polyhaven.py"
$P models 2k cardboard_box_01 ClassicNightstand_01 painted_wooden_nightstand alarm_clock_01 desk_lamp_arm_01 sofa_02 sofa_03 modern_coffee_table_01 modern_wooden_cabinet drawer_cabinet throw_pillows_01 potted_plant_04 modern_ceiling_lamp_01 standing_picture_frame_01 hanging_picture_frame_01 ornate_mirror_01 electric_stove wooden_cutting_board fish_knife dining_table dining_chair_02 wall_clock wooden_bookshelf_worn rubber_boots vintage_suitcase steel_frame_shelves_01 lightbulb_led street_lamp_01 multi_cleaner_bottle plastic_crate_01 trashbag old_bed_frame wicker_basket_01 vintage_electric_kettle
$P models 1k decorative_book_set_01
$P textures 2k laminate_floor_02 laminate_floor_03 painted_plaster_wall white_plaster_02 long_white_tiles square_tiles_03 rough_linen cotton_jersey denim_fabric_03 waffle_pique_cotton dirty_carpet asphalt_02 leafy_grass red_brick_03
$P hdris 2k satara_night_no_lamps
du -sh blender-app blender/assets/ph blender/assets/mpfb
