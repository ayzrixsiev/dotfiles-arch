-- Change the default Omarchy look'n'feel.

-- Do task popup: slide down out of the top bar instead of fading in place.
hl.layer_rule({ match = { namespace = "^do$" }, animation = "slide top" })
