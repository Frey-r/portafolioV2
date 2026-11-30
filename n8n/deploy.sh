#!/usr/bin/env bash
# Deploys n8n/contact-onboarding.json to the n8n container on the Raspberry Pi.
# Run it on the Pi from the repo root:  bash n8n/deploy.sh
#
# n8n 2.1.x quirks this works around:
#  - import:workflow refuses an active workflow, so the file is stored with "active": false.
#  - import:workflow does not write workflow_history, so publish:workflow cannot find the
#    imported version. The script copies the draft into workflow_history before publishing.
#  - CLI changes only take effect after restarting n8n (~20 s without webhooks).
set -euo pipefail

WF_ID=DQshYIhkYAqY9FRN
FILE=n8n/contact-onboarding.json

VERSION=$(python3 -c "import json,sys; print(json.load(open('$FILE'))[0]['versionId'])")
U=$(docker exec n8n_db printenv POSTGRES_USER)
D=$(docker exec n8n_db printenv POSTGRES_DB)
q() { docker exec n8n_db psql -U "$U" -d "$D" -At -c "$1"; }

mkdir -p n8n/backups
docker exec n8n n8n export:workflow --id="$WF_ID" --output=/tmp/wf-backup.json >/dev/null 2>&1
docker cp n8n:/tmp/wf-backup.json "n8n/backups/$(date +%Y%m%d-%H%M%S).json"

docker cp "$FILE" n8n:/tmp/wf-import.json
docker exec n8n n8n import:workflow --input=/tmp/wf-import.json 2>&1 | grep -v 'Error tracking'

q "insert into workflow_history (\"versionId\",\"workflowId\",authors,\"createdAt\",\"updatedAt\",nodes,connections,name,autosaved)
   select \"versionId\",id,'deploy.sh',now(),now(),nodes,connections,name,false
   from workflow_entity where id='$WF_ID' and \"versionId\"='$VERSION'
   on conflict do nothing"

docker exec n8n n8n publish:workflow --id="$WF_ID" --versionId="$VERSION" 2>&1 | grep -v 'Error tracking'
docker restart n8n >/dev/null
echo "Published $VERSION; n8n restarted."
