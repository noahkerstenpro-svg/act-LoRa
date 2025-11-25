import os
import sys
import logging
import paho.mqtt.client as mqtt
import json
import datetime
import mysql.connector
import random

# --- Configuration ---
BROKER_ADDRESS = "192.168.1.32"  # MQTT non sécurisé sur port 1883
BROKER_PORT = 1883
QOS = 0  # Qualité de service

DEVICE_TOPIC = "application/cc583b3e-d707-49a2-87f6-663f3f4cf130/device/e720c2b294538f31/event/up"

# Base de données MySQL
conn = mysql.connector.connect(
     host="192.168.1.126",
     user="root",
     password="root",
     database="LoraCiel"
)
cursor = conn.cursor()

# --- Fonctions utilitaires ---
def stop(client):
    client.disconnect()
    print("\nFin")
    sys.exit(0)

# ⚡ Ajout Auto Device ⚡
def ensure_device(id_device):
    cursor.execute("SELECT id_device FROM Device WHERE id_device=%s", (id_device,))
    result = cursor.fetchone()
    if result is None:
        print(f"➡ Ajout Device : {id_device}")
        cursor.execute(
            "INSERT INTO Device (id_device, type) VALUES (%s, %s)",
            (id_device, "Capteur_LoRa")
        )
        conn.commit()

# ⚡ Ajout Auto Gateway ⚡
def ensure_gateway(id_gateway):
    cursor.execute("SELECT id_gateway FROM Gateway WHERE id_gateway=%s", (id_gateway,))
    result = cursor.fetchone()
    if result is None:
        print(f"➡ Ajout Gateway : {id_gateway}")
        cursor.execute(
            "INSERT INTO Gateway (id_gateway, numero, description) VALUES (%s, %s, %s)",
            (id_gateway, 0, "Gateway auto-enregistrée")
        )
        conn.commit()

# --- Callbacks adaptés Paho 2.x ---
def on_connect(client, userdata, flags, rc, properties=None):
    if rc == 0:
        print("\nConnexion OK avec le MQTT broker")
    else:
        print("\nErreur de connexion = " + str(rc))


def on_message(client, userdata, message):
    print(f"\nMessage reçu du topic '{message.topic}' avec QoS={message.qos}")
    try:
        parsed_json = json.loads(message.payload)
        print("Payload brut:\n", json.dumps(parsed_json, indent=4))

        if "object" in parsed_json:

            # les valeurs correctes dans ton JSON
            temp_max = parsed_json['object']['temperatureSensor'].get('2')
            temp_min = parsed_json['object']['temperatureSensor'].get('225')

            # rxInfo[0]
            first_rx = parsed_json['rxInfo'][0]
            id_gateway = first_rx.get('gatewayId')
            rssi = first_rx.get('rssi')

            # autres valeurs
            id_device = parsed_json['deviceInfo'].get('devEui')
            timep = datetime.datetime.now()

            print(f"Temp min: {temp_min}, Temp max: {temp_max}")
            print(f"Gateway: {id_gateway}, RSSI: {rssi}")
            print(f"Device: {id_device}")

            # ⚡ Auto création Device + Gateway
            ensure_device(id_device)
            ensure_gateway(id_gateway)

            # --- INSERT MESURE (correct) ---
            sql = """
            INSERT INTO Mesure (temp_min, temp_max, id_gateway, id_device, RSSI, timep)
            VALUES (%s, %s, %s, %s, %s, %s)
            """

            val = (temp_min, temp_max, id_gateway, id_device, rssi, timep)
            cursor.execute(sql, val)
            conn.commit()

            print("✔️ Mesure enregistrée !")

        else:
            print("Pas de bonnes données")

    except Exception as e:
        print("Erreur traitement message:", e)


def on_subscribe(client, userdata, mid, granted_qos, properties=None):
    print(f"\nSouscription au topic {mid} avec QoS={granted_qos}")


def on_disconnect(client, userdata, rc, properties=None):
    print(f"\nDéconnexion du broker, rc={rc}")


# --- Création du client ---
client_id = f'python-mqtt-{random.randint(0,1000)}'
mqttc = mqtt.Client(client_id=client_id)

# Assignation des callbacks
mqttc.on_connect = on_connect
mqttc.on_message = on_message
mqttc.on_subscribe = on_subscribe
mqttc.on_disconnect = on_disconnect

# Connexion au broker non sécurisé
mqttc.connect(BROKER_ADDRESS, BROKER_PORT, 60)
mqttc.subscribe(DEVICE_TOPIC, QOS)

# --- Boucle principale ---
print("Boucle infinie MQTT...")
try:
    while True:
        mqttc.loop(10)  # Timeout 10s
        print(".", end="", flush=True)
except KeyboardInterrupt:
    stop(mqttc)
