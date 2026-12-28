//! Who is asking: the peer, or what a trusted proxy says about it.

use std::{
    net::{IpAddr, Ipv4Addr, SocketAddr},
    sync::Once,
};

use anyhow::Context;
use axum::{
    extract::ConnectInfo,
    http::{Extensions, HeaderMap},
};

const FORWARDED: &str = "x-forwarded-for";

/// Addresses and networks whose `X-Forwarded-For` is believed.
#[derive(Clone, Default)]
pub struct Proxies(Vec<(u128, u32)>);

/// IPv4 as mapped IPv6, so that one comparison fits both.
fn bits(ip: IpAddr) -> u128 {
    match ip {
        IpAddr::V4(ip) => ip.to_ipv6_mapped().to_bits(),
        IpAddr::V6(ip) => ip.to_bits(),
    }
}

fn mask(prefix: u32) -> u128 {
    u128::MAX.checked_shl(128 - prefix).unwrap_or(0)
}

impl Proxies {
    /// `127.0.0.1, 172.30.46.0/24`
    pub fn parse(list: &str) -> anyhow::Result<Self> {
        list.split(',')
            .map(str::trim)
            .filter(|item| !item.is_empty())
            .map(|item| {
                let (ip, prefix) = match item.split_once('/') {
                    Some((ip, prefix)) => (ip, Some(prefix.parse::<u32>()?)),
                    None => (item, None),
                };
                let ip: IpAddr = ip.parse()?;
                let own = if ip.is_ipv4() { 32 } else { 128 };
                let prefix = prefix.unwrap_or(own);
                anyhow::ensure!(prefix <= own, "prefix longer than {own}");
                Ok((bits(ip), prefix + 128 - own))
            })
            .collect::<anyhow::Result<_>>()
            .map(Self)
            .with_context(|| format!("not a list of addresses or networks: {list:?}"))
    }

    fn contains(&self, ip: IpAddr) -> bool {
        let ip = bits(ip);
        self.0
            .iter()
            .any(|(network, prefix)| (network ^ ip) & mask(*prefix) == 0)
    }

    pub fn client(&self, headers: &HeaderMap, extensions: &Extensions) -> IpAddr {
        static WARN: Once = Once::new();
        let peer = extensions
            .get::<ConnectInfo<SocketAddr>>()
            .map_or(Ipv4Addr::LOCALHOST.into(), |info| {
                info.0.ip().to_canonical()
            });
        if !self.contains(peer) {
            if headers.contains_key(FORWARDED) {
                WARN.call_once(|| {
                    tracing::warn!(
                        "{peer} sends X-Forwarded-For but is not in E46_TRUSTED_PROXIES: if that \
                         is your proxy, add it, or all visitors share one limit for failed logins"
                    );
                });
            }
            return peer;
        }
        // From the right: everything left of the first unknown address may be made up.
        let hops: Vec<&str> = headers
            .get_all(FORWARDED)
            .iter()
            .filter_map(|value| value.to_str().ok())
            .flat_map(|value| value.split(','))
            .collect();
        let mut client = peer;
        for hop in hops.into_iter().rev() {
            let Ok(ip) = hop.trim().parse::<IpAddr>() else {
                break;
            };
            client = ip.to_canonical();
            if !self.contains(client) {
                break;
            }
        }
        client
    }
}

/// One household or server usually has a whole IPv6 /64 to itself.
pub fn throttle_key(ip: IpAddr) -> String {
    match ip {
        IpAddr::V4(ip) => ip.to_string(),
        IpAddr::V6(ip) => format!("{:x}/64", ip.to_bits() >> 64),
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn only_configured_proxies_are_believed() {
        let proxies = Proxies::parse("127.0.0.1, 172.30.46.0/24,fd00::/8").unwrap();
        let ip = |peer: &str, forwarded: &str| {
            let mut headers = HeaderMap::new();
            headers.insert(FORWARDED, forwarded.parse().unwrap());
            let mut extensions = Extensions::new();
            extensions.insert(ConnectInfo(peer.parse::<SocketAddr>().unwrap()));
            proxies.client(&headers, &extensions).to_string()
        };
        assert_eq!(ip("127.0.0.1:1", "6.6.6.6, 9.9.9.9"), "9.9.9.9");
        assert_eq!(ip("[::ffff:127.0.0.1]:1", "9.9.9.9"), "9.9.9.9");
        assert_eq!(
            ip("172.30.46.7:1", "6.6.6.6, 9.9.9.9, 127.0.0.1"),
            "9.9.9.9"
        );
        assert_eq!(ip("172.30.47.7:1", "9.9.9.9"), "172.30.47.7");
        assert_eq!(ip("[fd12::1]:1", "2001:db8::5"), "2001:db8::5");
        assert_eq!(ip("127.0.0.1:1", "9.9.9.9, junk"), "127.0.0.1");
        assert_eq!(ip("8.8.8.8:1", "127.0.0.1"), "8.8.8.8");
        assert!(!Proxies::default().contains(Ipv4Addr::LOCALHOST.into()));
        assert!(
            Proxies::parse("0.0.0.0/0")
                .unwrap()
                .contains([1, 2, 3, 4].into())
        );
        assert!(
            !Proxies::parse("0.0.0.0/0")
                .unwrap()
                .contains("2001::1".parse().unwrap())
        );
        for bad in ["proxy", "10.0.0.0/33", "10.0.0.0/x"] {
            assert!(Proxies::parse(bad).is_err(), "{bad}");
        }
    }

    #[test]
    fn neighbours_in_a_v6_network_count_as_one() {
        let key = |ip: &str| throttle_key(ip.parse().unwrap());
        assert_eq!(key("2001:db8:1:2::1"), key("2001:db8:1:2:ffff::9"));
        assert_ne!(key("2001:db8:1:2::1"), key("2001:db8:1:3::1"));
    }
}
