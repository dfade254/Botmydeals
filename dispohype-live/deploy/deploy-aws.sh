#!/usr/bin/env bash
# DispoHype Live on AWS at the lowest cost: run this in AWS CloudShell
# (AWS console → the >_ icon at the top). It needs no keys: CloudShell is already logged in.
#
#   ./deploy-aws.sh create live.dispohype.com [instance-type]   first-time setup
#   ./deploy-aws.sh update                                       push new player/token code to Lambda
#   ./deploy-aws.sh status                                       is the video server running?
#   ./deploy-aws.sh start | stop                                 manual control (normally automatic)
#   ./deploy-aws.sh secrets                                      show the values Bubble needs
#
# What it creates (all named "dispohype-live"):
#   - EC2 video server (Ubuntu 24.04, default c7i.xlarge), 16 GB disk, fixed IP (Elastic IP).
#     It starts when a host opens the host page and powers itself off when nobody is live.
#   - Lambda function + public Function URL: tokens for Bubble, the player script,
#     and starting the EC2 server. Always on; within the Lambda free tier at this volume.
#   - Security group (video ports), IAM roles (Lambda may only start/describe this one instance).
# State and secrets are kept in ~/.dispohype-live/ (CloudShell's home persists).
set -euo pipefail

NAME=dispohype-live
DIR="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$DIR/.." && pwd)"
STATE_DIR="$HOME/.dispohype-live"
STATE="$STATE_DIR/state.env"
SECRETS="$STATE_DIR/secrets.env"
mkdir -p "$STATE_DIR" && chmod 700 "$STATE_DIR"

log() { printf '\n== %s\n' "$*"; }
need() { command -v "$1" >/dev/null || { echo "missing tool: $1"; exit 1; }; }
save() { grep -v "^$1=" "$STATE" 2>/dev/null > "$STATE.tmp" || true; echo "$1=$2" >> "$STATE.tmp"; mv "$STATE.tmp" "$STATE"; }
load() { [ -f "$STATE" ] && . "$STATE"; [ -f "$SECRETS" ] && . "$SECRETS"; return 0; }
rnd() { head -c 64 /dev/urandom | base64 | tr -dc 'A-Za-z0-9' | head -c "$1"; }
retry() { local n=0; until "$@"; do n=$((n+1)); [ $n -ge 8 ] && return 1; echo "  (waiting for AWS, retry $n)"; sleep 6; done; }

REGION="${AWS_REGION:-$(aws configure get region 2>/dev/null || true)}"
[ -n "$REGION" ] || { echo "Set a region first, e.g. export AWS_REGION=us-east-1"; exit 1; }
export AWS_REGION="$REGION" AWS_PAGER=""

lambda_env_json() {
  python3 - "$@" <<'PY'
import json, os
keys = ["LIVEKIT_URL", "LIVEKIT_API_KEY", "LIVEKIT_API_SECRET", "BUBBLE_SHARED_SECRET", "DEMO_PASSCODE", "INSTANCE_ID", "ALLOWED_ORIGINS"]
print(json.dumps({"Variables": {k: os.environ.get(k, "") for k in keys}}))
PY
}

build_lambda() {
  log "Building Lambda package"
  (cd "$ROOT/server" && npm ci --no-audit --no-fund --silent && npm run --silent build:lambda)
}

user_data() {
  # Packs the server files into the EC2 first-boot script (must stay under 16 KB).
  local bundle
  bundle=$(cd "$DIR" && tar czf - docker-compose.yml Caddyfile livekit.yaml idle-shutdown.py server-setup.sh | base64 -w0)
  cat <<EOF
#!/bin/bash
set -euo pipefail
mkdir -p /opt/dispohype && cd /opt/dispohype
echo '$bundle' | base64 -d | tar xzf -
cat > .env <<ENV
DOMAIN=$DOMAIN
LIVEKIT_API_KEY=$LIVEKIT_API_KEY
LIVEKIT_API_SECRET=$LIVEKIT_API_SECRET
IDLE_MIN=10
LOBBY_MAX_MIN=60
BOOT_GRACE_MIN=15
ENV
bash ./server-setup.sh
EOF
}

cmd_create() {
  DOMAIN="${1:-}"; TYPE="${2:-c7i.xlarge}"
  [ -n "$DOMAIN" ] || { echo "usage: ./deploy-aws.sh create live.yourdomain.com [instance-type]"; exit 1; }
  need aws; need node; need npm; need zip; need python3
  load
  if [ -n "${INSTANCE_ID:-}" ]; then echo "Already created (instance $INSTANCE_ID). Use: ./deploy-aws.sh update"; exit 1; fi

  if [ ! -f "$SECRETS" ]; then
    log "Generating secrets → $SECRETS"
    umask 077
    cat > "$SECRETS" <<EOF
LIVEKIT_API_KEY=API$(rnd 12)
LIVEKIT_API_SECRET=$(rnd 48)
BUBBLE_SHARED_SECRET=$(rnd 40)
DEMO_PASSCODE=$(rnd 8)
EOF
  fi
  . "$SECRETS"
  save DOMAIN "$DOMAIN"
  ACCOUNT=$(aws sts get-caller-identity --query Account --output text)

  log "Network (default VPC, security group)"
  VPC=$(aws ec2 describe-vpcs --filters Name=isDefault,Values=true --query 'Vpcs[0].VpcId' --output text)
  [ "$VPC" != "None" ] || { echo "No default VPC in $REGION. Create one: aws ec2 create-default-vpc"; exit 1; }
  SG=$(aws ec2 create-security-group --group-name "$NAME" --description "DispoHype Live video server" --vpc-id "$VPC" --query GroupId --output text)
  save SG_ID "$SG"
  aws ec2 authorize-security-group-ingress --group-id "$SG" --ip-permissions \
    'IpProtocol=tcp,FromPort=80,ToPort=80,IpRanges=[{CidrIp=0.0.0.0/0}]' \
    'IpProtocol=tcp,FromPort=443,ToPort=443,IpRanges=[{CidrIp=0.0.0.0/0}]' \
    'IpProtocol=tcp,FromPort=7881,ToPort=7881,IpRanges=[{CidrIp=0.0.0.0/0}]' \
    'IpProtocol=udp,FromPort=3478,ToPort=3478,IpRanges=[{CidrIp=0.0.0.0/0}]' \
    'IpProtocol=udp,FromPort=50000,ToPort=60000,IpRanges=[{CidrIp=0.0.0.0/0}]' \
    'IpProtocol=udp,FromPort=30000,ToPort=40000,IpRanges=[{CidrIp=0.0.0.0/0}]' >/dev/null

  log "Server role (lets you open a terminal via Session Manager; no SSH port needed)"
  aws iam create-role --role-name "$NAME-server" --assume-role-policy-document \
    '{"Version":"2012-10-17","Statement":[{"Effect":"Allow","Principal":{"Service":"ec2.amazonaws.com"},"Action":"sts:AssumeRole"}]}' >/dev/null
  aws iam attach-role-policy --role-name "$NAME-server" --policy-arn arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore
  aws iam create-instance-profile --instance-profile-name "$NAME-server" >/dev/null
  aws iam add-role-to-instance-profile --instance-profile-name "$NAME-server" --role-name "$NAME-server"

  log "Video server ($TYPE)"
  AMI=$(aws ssm get-parameter --name /aws/service/canonical/ubuntu/server/24.04/stable/current/amd64/hvm/ebs-gp3/ami-id --query Parameter.Value --output text)
  user_data > "$STATE_DIR/user-data.sh"
  [ "$(wc -c < "$STATE_DIR/user-data.sh")" -lt 16000 ] || { echo "user-data too large"; exit 1; }
  run() {
    aws ec2 run-instances --image-id "$AMI" --instance-type "$TYPE" --security-group-ids "$SG" \
      --iam-instance-profile Name="$NAME-server" \
      --instance-initiated-shutdown-behavior stop \
      --metadata-options HttpTokens=required,HttpEndpoint=enabled \
      --block-device-mappings '[{"DeviceName":"/dev/sda1","Ebs":{"VolumeSize":16,"VolumeType":"gp3","DeleteOnTermination":true}}]' \
      --tag-specifications "ResourceType=instance,Tags=[{Key=Name,Value=$NAME}]" \
      --user-data "file://$STATE_DIR/user-data.sh" --query 'Instances[0].InstanceId' --output text
  }
  INSTANCE_ID=$(retry run)   # retried: a new instance profile takes a few seconds to be usable
  save INSTANCE_ID "$INSTANCE_ID"
  aws ec2 wait instance-running --instance-ids "$INSTANCE_ID"

  log "Fixed IP address (Elastic IP)"
  read -r ALLOC IP < <(aws ec2 allocate-address --domain vpc --query '[AllocationId,PublicIp]' --output text)
  save EIP_ALLOC "$ALLOC"; save EIP "$IP"
  aws ec2 associate-address --instance-id "$INSTANCE_ID" --allocation-id "$ALLOC" >/dev/null

  log "Lambda role (may only start/describe this one server)"
  aws iam create-role --role-name "$NAME-lambda" --assume-role-policy-document \
    '{"Version":"2012-10-17","Statement":[{"Effect":"Allow","Principal":{"Service":"lambda.amazonaws.com"},"Action":"sts:AssumeRole"}]}' >/dev/null
  aws iam attach-role-policy --role-name "$NAME-lambda" --policy-arn arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole
  aws iam put-role-policy --role-name "$NAME-lambda" --policy-name start-video-server --policy-document "{
    \"Version\":\"2012-10-17\",\"Statement\":[
      {\"Effect\":\"Allow\",\"Action\":\"ec2:StartInstances\",\"Resource\":\"arn:aws:ec2:$REGION:$ACCOUNT:instance/$INSTANCE_ID\"},
      {\"Effect\":\"Allow\",\"Action\":\"ec2:DescribeInstances\",\"Resource\":\"*\"}]}"

  build_lambda
  log "Lambda function"
  export LIVEKIT_URL="wss://$DOMAIN" INSTANCE_ID LIVEKIT_API_KEY LIVEKIT_API_SECRET BUBBLE_SHARED_SECRET DEMO_PASSCODE
  lambda_env_json > "$STATE_DIR/lambda-env.json"
  mkfn() {
    aws lambda create-function --function-name "$NAME" --runtime nodejs22.x --architectures arm64 \
      --role "arn:aws:iam::$ACCOUNT:role/$NAME-lambda" --handler lambda.handler \
      --zip-file "fileb://$ROOT/server/dist/lambda.zip" --timeout 30 --memory-size 256 \
      --environment "file://$STATE_DIR/lambda-env.json" >/dev/null
  }
  retry mkfn   # retried: a new IAM role takes a few seconds to be usable by Lambda
  aws lambda wait function-active-v2 --function-name "$NAME"
  URL=$(aws lambda create-function-url-config --function-name "$NAME" --auth-type NONE --query FunctionUrl --output text)
  aws lambda add-permission --function-name "$NAME" --statement-id public-url --action lambda:InvokeFunctionUrl \
    --principal '*' --function-url-auth-type NONE >/dev/null
  # Newer accounts also require InvokeFunction for public function URLs; harmless where not needed.
  aws lambda add-permission --function-name "$NAME" --statement-id public-url-invoke --action lambda:InvokeFunction \
    --principal '*' --invoked-via-function-url >/dev/null 2>&1 || true
  save LAMBDA_URL "${URL%/}"

  cmd_secrets
  cat <<EOF

NEXT STEPS
 1. DNS: add an A record   $DOMAIN  →  $IP
 2. The server installs itself now (~3 min). It obtains its HTTPS certificate once DNS points to it.
    It powers itself off after ~15 min with nobody live. That's expected: opening the host page starts it.
 3. Test: open ${URL%/}/host.html on phone A (passcode above), then the viewer link on phone B.
 4. Bubble: see docs/03-bubble-setup.md (API Connector URL and header script are above).
EOF
}

cmd_update() {
  load; need aws; need npm; need zip
  [ -n "${INSTANCE_ID:-}" ] || { echo "Run create first."; exit 1; }
  build_lambda
  aws lambda update-function-code --function-name "$NAME" --zip-file "fileb://$ROOT/server/dist/lambda.zip" >/dev/null
  aws lambda wait function-updated-v2 --function-name "$NAME"
  export LIVEKIT_URL="wss://$DOMAIN" INSTANCE_ID LIVEKIT_API_KEY LIVEKIT_API_SECRET BUBBLE_SHARED_SECRET DEMO_PASSCODE
  lambda_env_json > "$STATE_DIR/lambda-env.json"
  aws lambda update-function-configuration --function-name "$NAME" --environment "file://$STATE_DIR/lambda-env.json" >/dev/null
  echo "Lambda updated."
}

cmd_status() {
  load
  echo "Video server: $(aws ec2 describe-instances --instance-ids "$INSTANCE_ID" --query 'Reservations[0].Instances[0].State.Name' --output text)  ($INSTANCE_ID, $EIP)"
  echo "Lambda URL:   $LAMBDA_URL"
}

cmd_secrets() {
  load
  cat <<EOF

VALUES FOR BUBBLE (keep the secret private)
  Header script:          <script src="$LAMBDA_URL/sdk/dispohype-live.js"></script>
  Video server address:   wss://$DOMAIN
  API Connector call URL: $LAMBDA_URL/api/token
  API Connector header:   Authorization: Bearer $BUBBLE_SHARED_SECRET
  Test pages passcode:    $DEMO_PASSCODE   (turn off later: DEMO_PASSCODE= in $SECRETS, then ./deploy-aws.sh update)
EOF
}

case "${1:-}" in
  create) shift; cmd_create "$@" ;;
  update) cmd_update ;;
  status) cmd_status ;;
  start) load; aws ec2 start-instances --instance-ids "$INSTANCE_ID" >/dev/null; echo starting ;;
  stop) load; aws ec2 stop-instances --instance-ids "$INSTANCE_ID" >/dev/null; echo stopping ;;
  secrets) cmd_secrets ;;
  *) sed -n '2,20p' "$0" ;;
esac
