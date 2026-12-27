#!/usr/bin/env bash
set -euo pipefail

sudo firewall-cmd --permanent --add-port=9239/tcp
sudo firewall-cmd --permanent --add-port=33089/tcp

sudo firewall-cmd --permanent --add-rich-rule='rule family="ipv4" port port="9239" protocol="tcp" limit value="30/m" accept'
sudo firewall-cmd --permanent --add-rich-rule='rule family="ipv4" port port="33089" protocol="tcp" limit value="30/m" accept'

sudo firewall-cmd --reload
sudo firewall-cmd --list-all
