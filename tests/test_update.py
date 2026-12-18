from ecoser import update


def test_parse_and_outdated():
	assert update.parse('v0.3.111') == update.parse('0.3.111') < update.parse('0.3.118.dev0')
	assert update.outdated('0.3.110', 'v0.3.111')
	assert not update.outdated('0.3.111', 'v0.3.111')
	assert not update.outdated('0.3.111', None)  # without a connection, keep what is installed
	assert update.outdated(None, 'v0.3.111')
