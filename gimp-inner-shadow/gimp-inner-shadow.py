#!/usr/bin/env python3
# -*- coding: utf-8 -*-
#
# Inner Shadow – Python-Fu für GIMP 3.0
#


import builtins
import gettext
import os
import sys
import gi
gi.require_version('Gimp', '3.0')
from gi.repository import Gimp
gi.require_version('GimpUi', '3.0')
from gi.repository import GimpUi
gi.require_version('Gegl', '0.4')
gi.require_version('Gtk', '3.0')
gi.require_version('Gtk', '3.0')
from gi.repository import Gtk
gi.require_version('Gdk', '3.0')
from gi.repository import Gdk
from gi.repository import Gegl
from gi.repository import GObject
from gi.repository import GLib

def N_(message):
	return message
def _(message):
	return GLib.dgettext(None, message)

"""
Inner Shadow – Filter > Light and Shadow > Shadow > Inner Shadow…
"""
class InnerShadowPlugin (Gimp.PlugIn):
	## GimpPlugIn virtual methods ##
	def do_query_procedures(self):
		# Name under which the plugin is registered in the PDB
		return [ "plug-in-inner-shadow-python" ]

	def do_create_procedure(self, name):
		# Create new image procedure
		procedure = Gimp.ImageProcedure.new(self, name, Gimp.PDBProcType.PLUGIN, self.run, None)
		# All image types are supported
		procedure.set_image_types("*")
		procedure.set_sensitivity_mask (Gimp.ProcedureSensitivityMask.DRAWABLE | Gimp.ProcedureSensitivityMask.DRAWABLES)
		# Create menu label Inner Shadow
		procedure.set_menu_label(_("Inner shadow…"))
		# Icon name
		procedure.set_icon_name(GimpUi.ICON_GEGL)
		# Specify the path in which the plugin can be accessed.
		procedure.add_menu_path('<Image>/Filters/Light and Shadow/')
		# Create documentation
		procedure.set_documentation(
			_("Plug-In Inner Shadow in Python 3"),
			_(
				"It creates an inner shadow on a new level. "
				"Duplicate the layer, create a layer mask from the selection, "
				"and apply brightness and Gaussian blur."
			),
			name
		)
		# Author
		procedure.set_attribution("Zupfel", "Zupfel", "2025")
		
		# === Parameter registrieren ===
		
		# 1) Shadow Size (int)
		procedure.add_int_argument(
			"shadow-size",
			_("Shadow size (px)"),
			_("Specifies how many pixels within the selection should be scaled inwards."),
			0,		# min
			127,	# max
			10,		# default
			GObject.ParamFlags.READWRITE
		)
		
		# 2) Darkness Strength (double)
		procedure.add_double_argument(
			"darkness",
			_("Strength"),
			_("Strength of the shadow"),
			1.0,	# min
			127.0,	# max
			50.0,	# default
			GObject.ParamFlags.READWRITE
		)
		
		# 3) X-Size (double)
		procedure.add_double_argument(
			"radius-x",
			_("X-Size"),
			_("X-Size for the Gaussian blur filter."),
			0.1,	# min
			100.0,	# max
			5.5,	# default
			GObject.ParamFlags.READWRITE
		)
		
		# 4) Y--Size (double)
		procedure.add_double_argument(
			"radius-y",
			_("Y-Size"),
			_("Y-Size for the Gaussian blur filter."),
			0.1,	# min
			100.0,	# max
			5.5,	# default
			GObject.ParamFlags.READWRITE
		)
		
		# 5) Opacity (double)
		procedure.add_double_argument(
			"opacity",
			_("Opacity (%)"),
			_("Opacity for the layer."),
			0.1,	# min
			100.0,	# max
			33.3,	# default
			GObject.ParamFlags.READWRITE
		)
		
		return procedure

	# === Main logic of the plugin ===
	def run(self, procedure, run_mode, image, drawables, config, run_data):
		# Check if only exactly one layer is being processed.
		if len(drawables) != 1:
			msg = _("'{0}' only works with exactly one level.").format(procedure.get_name())
			error = GLib.Error.new_literal(Gimp.PlugIn.error_quark(), msg, 0)
			
			return procedure.new_return_values(Gimp.PDBStatusType.CALLING_ERROR, error)
		else:
			drawable = drawables[0]
		
		layer = drawables[0]
		dialog = None
		
		# Dialog window
		if run_mode == Gimp.RunMode.INTERACTIVE:
			# Initialize UI
			GimpUi.init("plug-in-inner-shadow-py3.py")
			
			# Create UI dialog
			dialog = GimpUi.ProcedureDialog.new(procedure, config, _("Plug-In Inner Shadow"))
			
			# Order of fields in the dialog
			dialog.fill([
				"shadow-size",
				"darkness",
				"radius-x",
				"radius-y",
				"opacity"
			])
			
			if not dialog.run():
				dialog.destroy()
				
				return procedure.new_return_values(Gimp.PDBStatusType.CANCEL, GLib.Error())
			
		# Retrieve parameters from the config object
		shadow_size = config.get_property("shadow-size")
		darkness = config.get_property("darkness")
		radius_x = config.get_property("radius-x")
		radius_y = config.get_property("radius-y")
		opacity = config.get_property("opacity")
		
		Gimp.context_push()
		image.undo_group_start()
		
		try:
			self._apply_inner_shadow(
				image=image,
				layer=drawable,
				shadow_size=shadow_size,
				darkness=darkness,
				radius_x=radius_x,
				radius_y=radius_y,
				opacity=opacity
			)
			
			Gimp.displays_flush()
			image.undo_group_end()
			status = Gimp.PDBStatusType.SUCCESS
			error = GLib.Error()
		
		except Exception as e:
			# BIn case of error, close the undo group cleanly.
			image.undo_group_end()
			
			msg = _("Inner Shadow Plugin Error: {0}").format(str(e))
			error = GLib.Error.new_literal(Gimp.PlugIn.error_quark(), msg, 0)
			status = Gimp.PDBStatusType.EXECUTION_ERROR
		
		finally:
			Gimp.context_pop()
			
			if dialog is not None:
				dialog.destroy()
		
				return procedure.new_return_values(status, error)

	# === Effect implementation ===
	def _apply_inner_shadow(self, image, layer, shadow_size, darkness, radius_x, radius_y, opacity):
		# Duplicate layer
		inner_layer = Gimp.Layer.new_from_drawable(layer, image)
		inner_layer.set_name("Inner Shadow")
		
		# Insert a new layer directly above the original layer
		parent = layer.get_parent()
		pos = image.get_item_position(layer)
		image.insert_layer(inner_layer, parent, pos)
		
		# Remove pixel blocking
		try:
			inner_layer.set_lock_content(False)
		except Exception:
			pass
		
		# Remove position and size lock
		try:
			inner_layer.set_lock_position(False)
		except Exception:
			pass
		
		# Remove visibility restriction
		try:
			inner_layer.set_lock_visibility(False)
		except Exception:
			pass
		
		# Unblock alpha channel
		try:
			inner_layer.set_lock_alpha(False)
		except Exception:
			pass
		
		# Selection from alpha channel
		image.select_item(Gimp.ChannelOps.REPLACE, inner_layer)
		
		# Shadow size
		if shadow_size > 0:
			Gimp.Selection.shrink(image, int(shadow_size))
		
		# Invert selection
		Gimp.Selection.invert(image)
		
		# Add layer mask from selection
		mask = inner_layer.create_mask(Gimp.AddMaskType.SELECTION)
		inner_layer.add_mask(mask)
		
		# Clear selection
		Gimp.Selection.none(image)
		
		# Adjust brightness and contrast
		brightness_filter = Gimp.DrawableFilter.new(inner_layer, "gegl:brightness-contrast", "")
		
		darkness = max(0.0, min(100.0, float(darkness)))
		brightness = -darkness / 100.0
		
		bc_cfg = brightness_filter.get_config()
		bc_cfg.set_property("brightness", brightness)
		bc_cfg.set_property("contrast", 0.0)
		brightness_filter.update()
		inner_layer.append_filter(brightness_filter)
		
		# Apply Gaussian blur
		blur_filter = Gimp.DrawableFilter.new(inner_layer, "gegl:gaussian-blur", "")
		
		blur_cfg = blur_filter.get_config()
		blur_cfg.set_property("std-dev-x", float(radius_x))
		blur_cfg.set_property("std-dev-y", float(radius_y))
		blur_filter.update()
		inner_layer.append_filter(blur_filter)
		
		# Set layer opacity
		opacity = max(0.0, min(100.0, float(opacity)))
		inner_layer.set_opacity(float(opacity))
		
		# Layer mode set to "Multiply"
		inner_layer.set_mode(Gimp.LayerMode.MULTIPLY)

Gimp.main(InnerShadowPlugin.__gtype__, sys.argv)