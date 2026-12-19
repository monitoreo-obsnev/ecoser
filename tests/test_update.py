from ecoser import update


def test_versions():
	assert update.parse('v0.3.111') == update.parse('0.3.111') < update.parse('0.3.118.dev0')
	assert update.outdated('0.3.121', '0.3.122')
	assert not update.outdated('0.3.122', '0.3.122')
	assert not update.outdated('0.3.121', None)  # without a connection, keep what is installed
	assert update.outdated(None, '0.3.122')


def test_the_package_version_of_a_release_is_not_its_tag():
	# the tag is the version of the QGIS plugin (v0.3.112); the package of that release is 0.3.122
	assert update.package_version('[project]\nname = "monitoreo"\nversion = "0.3.122"\n') == '0.3.122'
	assert update.package_version('[project]\nname = "x"\n') is None
	assert not update.outdated('0.3.122', update.package_version('version = "0.3.122"'))
