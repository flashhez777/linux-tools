from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
ENGINE = ROOT / "Enable-IPv6-Automatic-Network.ps1"
LAUNCHER = ROOT / "Enable-IPv6-Automatic-Network.bat"
README = ROOT / "README.md"
WORKFLOW = ROOT / ".github" / "workflows" / "windows-update-disable-ci.yml"


class IPv6AutomaticNetworkContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = ENGINE.read_text(encoding="utf-8-sig")
        cls.launcher = LAUNCHER.read_text(encoding="utf-8-sig")
        cls.readme = README.read_text(encoding="utf-8-sig")
        cls.workflow = WORKFLOW.read_text(encoding="utf-8-sig")

    def test_all_present_adapters_are_enumerated_including_hidden_adapters(self):
        self.assertIn("Get-NetAdapter -IncludeHidden", self.engine)
        self.assertIn("Status.ToString() -ne 'Not Present'", self.engine)
        self.assertIn("loopback", self.engine.lower())

    def test_non_ip_extension_adapters_are_skipped_instead_of_failed(self):
        self.assertIn("Get-NetIPInterface -InterfaceIndex ([int]$adapter.ifIndex)", self.engine)
        self.assertIn("no IPv4 or IPv6 interface is registered", self.engine)
        self.assertIn("present TCP/IP-capable adapter(s)", self.engine)
        self.assertIn("No present, non-loopback adapters with an IPv4 or IPv6 interface were found", self.engine)

    def test_ipv6_binding_and_system_wide_components_are_enabled(self):
        self.assertIn("Get-NetAdapterBinding", self.engine)
        self.assertIn("Enable-NetAdapterBinding", self.engine)
        self.assertIn("'ms_tcpip6'", self.engine)
        self.assertIn("'DisabledComponents'", self.engine)
        self.assertIn("-PropertyType DWord -Value 0", self.engine)
        self.assertIn("all native IPv6 components enabled", self.engine)

    def test_ipv4_address_gateway_and_subnet_are_returned_to_dhcp(self):
        self.assertIn("-AddressFamily IPv4 -Dhcp Enabled", self.engine)
        self.assertIn("Get-NetIPAddress -InterfaceIndex $interfaceIndex -AddressFamily IPv4", self.engine)
        self.assertIn("PrefixOrigin", self.engine)
        self.assertIn("Remove-NetIPAddress -InterfaceIndex $interfaceIndex -IPAddress $address.IPAddress", self.engine)
        self.assertIn("Get-NetRoute -InterfaceIndex $interfaceIndex -AddressFamily IPv4 -DestinationPrefix '0.0.0.0/0'", self.engine)
        self.assertIn("Remove-NetRoute -InterfaceIndex $interfaceIndex -DestinationPrefix '0.0.0.0/0'", self.engine)
        self.assertNotIn("'interface', 'ipv4', 'set', 'address'", self.engine)
        self.assertNotIn("'source=dhcp'", self.engine)

    def test_ipv4_static_addresses_and_default_routes_are_removed_even_when_dhcp_is_already_enabled(self):
        self.assertIn("$manualIPv4Addresses = @(", self.engine)
        self.assertIn("$manualIPv4DefaultRoutes = @(", self.engine)
        self.assertIn("[string]$_.Protocol -eq 'NetMgmt'", self.engine)
        self.assertIn("Set-NetIPInterface -InterfaceIndex $interfaceIndex -AddressFamily IPv4 -Dhcp Enabled", self.engine)
        self.assertIn("127\\.", self.engine)

    def test_static_ipv4_and_ipv6_cleanup_covers_both_policy_stores(self):
        self.assertIn("foreach ($policyStore in @('ActiveStore', 'PersistentStore'))", self.engine)
        self.assertIn("-PolicyStore $policyStore", self.engine)
        self.assertIn("Get-NetIPAddress -InterfaceIndex $interfaceIndex -AddressFamily IPv4 -PolicyStore $policyStore", self.engine)
        self.assertIn("Get-NetIPAddress -InterfaceIndex $interfaceIndex -AddressFamily IPv6 -PolicyStore $policyStore", self.engine)
        self.assertIn("Get-NetRoute -InterfaceIndex $interfaceIndex -AddressFamily IPv4 -DestinationPrefix '0.0.0.0/0' -PolicyStore $policyStore", self.engine)
        self.assertIn("Get-NetRoute -InterfaceIndex $interfaceIndex -AddressFamily IPv6 -DestinationPrefix '::/0' -PolicyStore $policyStore", self.engine)

    def test_validate_only_diagnoses_ipv6_bindings_without_changing_configuration(self):
        validation = self.engine.split("if ($ValidateOnly) {", 1)[1].split("if (-not (Test-IsAdministrator))", 1)[0]
        self.assertIn("Get-IPv6AdapterBindings -Adapter $adapter", validation)
        self.assertIn("IPv6 binding:", validation)
        self.assertIn("IPv4 DHCP:", validation)
        self.assertIn("IPv6 DHCP:", validation)
        self.assertNotIn("Enable-NetAdapterBinding", validation)
        self.assertNotIn("Set-NetIPInterface", validation)
        self.assertNotIn("Remove-NetIPAddress", validation)

    def test_script_leaves_dhcp_lease_acquisition_to_the_windows_dhcp_client(self):
        self.assertIn("Windows DHCP Client will acquire or renew leases automatically", self.engine)
        self.assertNotIn("ipconfig.exe\" /renew $adapter.Name", self.engine)
        self.assertNotIn("ipconfig.exe\" /renew6 $adapter.Name", self.engine)

    def test_ipv6_binding_lookup_uses_exact_interface_description(self):
        self.assertIn("$interfaceDescription = [string]$Adapter.InterfaceDescription", self.engine)
        self.assertIn("Get-NetAdapterBinding -InterfaceDescription $interfaceDescription", self.engine)
        self.assertIn("Enable-NetAdapterBinding -InputObject $disabledBindings", self.engine)
        self.assertNotIn("Get-NetAdapterBinding -Name $adapterName", self.engine)
        self.assertNotIn("Enable-NetAdapterBinding -Name $adapterName", self.engine)

    def test_ipv4_dhcp_configuration_is_idempotent_when_already_enabled(self):
        self.assertIn("Set-NetIPInterface -InterfaceIndex $interfaceIndex -AddressFamily IPv4 -Dhcp Enabled", self.engine)
        self.assertIn("$manualIPv4Addresses = @(", self.engine)
        self.assertIn("$manualIPv4DefaultRoutes = @(", self.engine)
        self.assertNotIn("'source=dhcp'", self.engine)
        self.assertNotIn("'set', 'address'", self.engine)
        self.assertNotIn("$ipv4Before", self.engine)
        self.assertNotIn("$netshName", self.engine)

    def test_ipv6_dhcpv6_and_router_advertisements_are_enabled(self):
        self.assertIn("Set-NetIPInterface -InterfaceIndex $interfaceIndex -AddressFamily IPv6 -Dhcp Enabled", self.engine)
        self.assertIn("Set-NetIPInterface -InterfaceIndex $interfaceIndex -AddressFamily IPv6 -RouterDiscovery Enabled", self.engine)
        self.assertIn("Router Advertisements provide SLAAC addressing and the IPv6 default route", self.engine)
        self.assertIn("-AddressFamily IPv6 -ManagedAddressConfiguration Enabled", self.engine)
        self.assertIn("-AddressFamily IPv6 -OtherStatefulConfiguration Enabled", self.engine)
        self.assertIn("rabaseddnsconfig=enabled", self.engine)
        self.assertIn("Get-NetIPAddress", self.engine)
        self.assertIn("PrefixOrigin", self.engine)
        self.assertIn("Get-NetRoute", self.engine)
        self.assertIn("DestinationPrefix '::/0'", self.engine)

    def test_dns_is_reset_to_automatically_supplied_servers(self):
        self.assertIn("Set-DnsClientServerAddress -InterfaceIndex ([int]$Adapter.ifIndex) -ResetServerAddresses", self.engine)
        self.assertIn("DHCP/RA", self.engine)
        self.assertIn("RDNSS (RFC 6106)", self.engine)

    def test_no_ipv4_literals_are_reused_as_ipv6_configuration(self):
        self.assertNotIn("192.168.", self.engine)
        self.assertNotIn("94.140.", self.engine)
        self.assertNotIn("NVIDIA", self.engine)
        self.assertIn("IPv6 has its own DHCPv6 state", self.engine)

    def test_adapter_admin_state_is_not_toggled_or_restarted(self):
        forbidden = ("Disable-NetAdapter", "Enable-NetAdapter -Name", "Restart-NetAdapter", "Admin=Disabled", "Admin=Enabled")
        for token in forbidden:
            with self.subTest(token=token):
                self.assertNotIn(token, self.engine)

    def test_launcher_supports_admin_elevation_and_non_mutating_validation(self):
        self.assertIn("fltmc", self.launcher.lower())
        self.assertIn("Start-Process", self.launcher)
        self.assertIn("-Verb RunAs", self.launcher)
        self.assertIn("-Wait -PassThru", self.launcher)
        self.assertIn("--validate", self.launcher)
        self.assertIn("-ValidateOnly", self.launcher)

    def test_admin_elevation_does_not_use_broken_split_path_working_directory(self):
        self.assertNotIn("Split-Path", self.launcher)
        self.assertNotIn("-WorkingDirectory", self.launcher)
        self.assertIn("Test-Path -LiteralPath $engine -PathType Leaf", self.launcher)
        self.assertIn("[System.IO.Path]::GetFullPath($engine)", self.launcher)
        self.assertIn("-File ' + [char]34 + $engine + [char]34", self.launcher)

    def test_validate_only_branch_precedes_all_configuration_writes(self):
        validation = self.engine.split("if ($ValidateOnly) {", 1)[1].split("if (-not (Test-IsAdministrator))", 1)[0]
        self.assertIn("exit 0", validation)
        self.assertNotIn("Set-NetIPInterface", validation)
        self.assertNotIn("Set-DnsClientServerAddress", validation)
        self.assertNotIn("New-ItemProperty", validation)

    def test_readme_documents_ipv6_router_advertisements_and_ipv4_ipv6_separation(self):
        self.assertIn("IPv6 and automatic DHCP network repair", self.readme)
        self.assertIn("Router Advertisements", self.readme)
        self.assertIn("cannot be copied into IPv6", self.readme)
        self.assertIn("Enable-IPv6-Automatic-Network.bat", self.readme)

    def test_windows_ci_parses_and_runs_the_non_mutating_validation(self):
        self.assertIn("Enable-IPv6-Automatic-Network.ps1", self.workflow)
        self.assertIn("Enable-IPv6-Automatic-Network.bat --validate", self.workflow)
        self.assertIn("tests/test_ipv6_automatic_network.py", self.workflow)




    def test_ipv4_and_ipv6_are_configured_independently_when_an_adapter_exposes_only_one_family(self):
        self.assertIn("function Set-AdapterIPv4Configuration", self.engine)
        self.assertIn("function Set-AdapterIPv6Configuration", self.engine)
        self.assertIn("if (@($ipInterfaces.IPv4).Count -gt 0)", self.engine)
        self.assertIn("Set-AdapterIPv6Configuration -Adapter $adapter", self.engine)
        self.assertIn("has not registered an IPv6 IP interface", self.engine)

    def test_ipv6_settings_are_applied_as_independent_operations(self):
        ipv6_section = self.engine.split("function Set-AdapterIPv6Configuration", 1)[-1].split("function Set-AdapterAutomaticDNS", 1)[0]
        self.assertIn("-AddressFamily IPv6 -Dhcp Enabled", ipv6_section)
        self.assertIn("-AddressFamily IPv6 -RouterDiscovery Enabled", ipv6_section)
        self.assertIn("-AddressFamily IPv6 -ManagedAddressConfiguration Enabled", ipv6_section)
        self.assertIn("-AddressFamily IPv6 -OtherStatefulConfiguration Enabled", ipv6_section)
        self.assertNotIn("-Dhcp Enabled -RouterDiscovery Enabled -ManagedAddressConfiguration Enabled -OtherStatefulConfiguration Enabled", ipv6_section)

    def test_configuration_logs_identify_the_failing_operation_and_cleanup_stage(self):
        self.assertIn("Configuring IPv4 DHCP", self.engine)
        self.assertIn("-Operation 'IPv6 DHCPv6'", self.engine)
        self.assertIn("-Operation 'IPv6 Router Discovery'", self.engine)
        self.assertIn("Cleaning IPv4 static addresses and default routes", self.engine)
        self.assertIn("Cleaning IPv6 static addresses and default routes", self.engine)

    def test_script_does_not_force_dhcp_renewals_on_interfaces_without_a_valid_lease_context(self):
        self.assertIn("Windows DHCP Client will acquire or renew leases automatically", self.engine)
        self.assertNotIn('ipconfig.exe" /renew $adapter.Name', self.engine)
        self.assertNotIn('ipconfig.exe" /renew6 $adapter.Name', self.engine)
        self.assertIn('ipconfig.exe" /flushdns', self.engine)

if __name__ == "__main__":
    unittest.main(verbosity=2)
