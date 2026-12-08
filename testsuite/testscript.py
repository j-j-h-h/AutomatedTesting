import logging
import re
from pathlib import Path

from pyats import aetest
from genie.testbed import load

log = logging.getLogger(__name__)
HERE = Path(__file__).resolve().parent
DEVICE_NAME = 'csr1000v-1'
EXPECTED_OSPF = '10.2.2.2/32'
EXPECTED_BGP = '10.22.22.22/32'

ROUTE = re.compile(r'^\s*(O|B)[ \t]+(\d+\.\d+\.\d+\.\d+/\d+)[ \t]+\[\d+/\d+\][ \t]+via[ \t]+([^,\s]+)', re.M)
EXTRA_HOP = re.compile(r'^[ \t]+\[\d+/\d+\][ \t]+via[ \t]+([^,\s]+)')


def extract_routes(output):
    routes = []
    current = None
    for line in output.splitlines():
        found = ROUTE.match(line)
        if found:
            code, prefix, hop = found.groups()
            current = {'protocol': 'OSPF' if code == 'O' else 'BGP',
                       'prefix': prefix, 'next_hops': [hop]}
            routes.append(current)
        elif current and (found := EXTRA_HOP.match(line)):
            current['next_hops'].append(found.group(1))
        elif line.strip():
            current = None
    return routes


class CommonSetup(aetest.CommonSetup):
    @aetest.subsection
    def connect_and_collect(self, testbed):
        device = testbed.devices[DEVICE_NAME]
        device.connect()
        self.parent.parameters['device'] = device
        output = device.execute('show ip route')
        routes = extract_routes(output)
        self.parent.parameters['routes'] = routes
        log.info('Filtered %d OSPF/BGP routes from show ip route', len(routes))
        for route in routes:
            log.info('%s %s via %s', route['protocol'], route['prefix'],
                     ', '.join(route['next_hops']))


class TestOSPF(aetest.Testcase):
    @aetest.test
    def expected_ospf_route(self, routes):
        matches = [r for r in routes if r['protocol'] == 'OSPF'
                   and r['prefix'] == EXPECTED_OSPF]
        if not matches:
            self.failed('Missing expected OSPF route ' + EXPECTED_OSPF)
        self.passed('OSPF route %s found via %s' %
                    (EXPECTED_OSPF, ', '.join(matches[0]['next_hops'])))

    @aetest.test
    def ospf_has_two_next_hops(self, routes):
        matches = [r for r in routes if r['protocol'] == 'OSPF'
                   and r['prefix'] == EXPECTED_OSPF]
        if not matches:
            self.failed('Cannot verify next hops: OSPF route is missing')
        hops = matches[0]['next_hops']
        if len(hops) < 2:
            self.failed('Expected at least 2 OSPF next hops, found %d' % len(hops))
        self.passed('OSPF route has %d next hops: %s' % (len(hops), ', '.join(hops)))


class TestBGP(aetest.Testcase):
    @aetest.test
    def expected_bgp_route(self, routes):
        matches = [r for r in routes if r['protocol'] == 'BGP'
                   and r['prefix'] == EXPECTED_BGP]
        if not matches:
            self.failed('Missing expected BGP route ' + EXPECTED_BGP)
        self.passed('BGP route %s found via %s' %
                    (EXPECTED_BGP, ', '.join(matches[0]['next_hops'])))


class CommonCleanup(aetest.CommonCleanup):
    @aetest.subsection
    def disconnect(self):
        device = self.parent.parameters.get('device')
        if device and device.is_connected():
            device.disconnect()


if __name__ == '__main__':
    aetest.main(testbed=load(str(HERE.parent / 'working-tb.yaml')))
