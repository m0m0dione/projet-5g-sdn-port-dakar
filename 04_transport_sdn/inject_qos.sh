#!/bin/bash
# Injection d'une regle haute priorite (Slice URLLC) sur s1 (DPID=1) vers UPF (port 1 -> s3)
curl -s -X POST -d '{
    "dpid": 1,
    "priority": 100,
    "match": {
        "eth_type": 2048,
        "ipv4_src": "10.0.0.1",
        "ipv4_dst": "10.0.0.100"
    },
    "actions": [
        {"type": "OUTPUT", "port": 1}
    ]
}' http://127.0.0.1:8080/stats/flowentry/add

echo "Regles OpenFlow actives sur s1 (DPID=1) :"
curl -s http://127.0.0.1:8080/stats/flow/1 | python3 -m json.tool
