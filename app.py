import gradio as gr
import json
import yaml
import matplotlib.pyplot as plt
import numpy as np
from evolution_graph import evolution_app
import tempfile
import time
import os

# ─── Premium CSS ──────────────────────────────────────────────────────────────
CSS = """
footer { visibility: hidden }
.hero-banner {
    background: linear-gradient(135deg, #4f46e5 0%, #7c3aed 50%, #a21caf 100%);
    border-radius: 16px;
    padding: 28px 36px;
    margin-bottom: 20px;
}
.glass-card {
    background: rgba(255,255,255,0.04) !important;
    border: 1px solid rgba(255,255,255,0.08) !important;
    border-radius: 16px !important;
    padding: 22px !important;
    backdrop-filter: blur(12px) !important;
    margin-bottom: 14px;
}
.step-badge { display: flex; align-items: center; gap: 10px; margin-bottom: 12px; }
.step-num {
    background: linear-gradient(135deg, #4f46e5, #7c3aed);
    color: white; width: 30px; height: 30px; border-radius: 50%;
    display: flex; align-items: center; justify-content: center;
    font-weight: 700; font-size: 0.9rem; flex-shrink: 0;
    box-shadow: 0 0 10px rgba(79,70,229,0.5);
}
.log-display {
    font-family: 'JetBrains Mono', monospace !important;
    font-size: 0.85rem; line-height: 1.7;
    height: 480px; overflow-y: auto; padding: 16px;
    border-radius: 10px; background: #020617 !important;
    border: 1px solid rgba(255,255,255,0.06) !important;
}
.status-bar {
    background: rgba(79,70,229,0.12);
    border: 1px solid rgba(79,70,229,0.25);
    border-radius: 8px; padding: 9px 14px;
    font-size: 0.83rem; color: #a78bfa; margin-top: 8px;
}
"""

# ─── Industry YAML Presets (raw YAML strings — industry standard format) ─────
SAMPLES = {

"🏥 Healthcare — Patient Records API": """\
openapi: 3.0.0
info:
  title: Patient Records API
  version: 2.1.0
  description: >
    Compliant with HL7 FHIR R4. Manages patient demographic data,
    clinical observations, and appointment scheduling for hospital EHR systems.
  contact:
    name: HealthTech API Team
    email: api@healthtech.example.com
  license:
    name: HIPAA-compliant Private

servers:
  - url: https://api.hospital.example.com/v2
    description: Production

security:
  - bearerAuth: []

tags:
  - name: patients
    description: Patient demographic records
  - name: appointments
    description: Scheduling operations

paths:
  /patients:
    get:
      tags: [patients]
      summary: Search patients
      parameters:
        - name: mrn
          in: query
          description: Medical Record Number
          schema:
            type: string
            pattern: '^MRN-\\d{8}$'
        - name: dob
          in: query
          description: Date of birth (ISO 8601)
          schema:
            type: string
            format: date
      responses:
        '200':
          description: Matched patient list
        '403':
          description: Insufficient role permissions
    post:
      tags: [patients]
      summary: Register new patient
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/Patient'
      responses:
        '201':
          description: Patient registered
        '409':
          description: MRN already exists

  /patients/{patientId}/observations:
    get:
      tags: [patients]
      summary: Get clinical observations for a patient
      parameters:
        - name: patientId
          in: path
          required: true
          schema:
            type: string
      responses:
        '200':
          description: List of observations
        '404':
          description: Patient not found

  /appointments:
    post:
      tags: [appointments]
      summary: Book an appointment
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/Appointment'
      responses:
        '201':
          description: Appointment confirmed
        '400':
          description: Slot unavailable

components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT
  schemas:
    Patient:
      type: object
      required: [mrn, firstName, lastName, dateOfBirth, gender]
      properties:
        mrn:
          type: string
          pattern: '^MRN-\\d{8}$'
          description: Unique Medical Record Number
          example: MRN-00123456
        firstName:
          type: string
          minLength: 1
          maxLength: 100
        lastName:
          type: string
          minLength: 1
          maxLength: 100
        dateOfBirth:
          type: string
          format: date
          description: ISO 8601 date of birth
        gender:
          type: string
          enum: [male, female, other, unknown]
        bloodType:
          type: string
          enum: [A+, A-, B+, B-, O+, O-, AB+, AB-]
        allergies:
          type: array
          items:
            type: string
    Appointment:
      type: object
      required: [patientId, doctorId, slotStart, slotEnd, department]
      properties:
        patientId:
          type: string
        doctorId:
          type: string
        slotStart:
          type: string
          format: date-time
        slotEnd:
          type: string
          format: date-time
        department:
          type: string
          enum: [cardiology, neurology, oncology, general, pediatrics]
        notes:
          type: string
          maxLength: 500
""",

"🏦 Banking — Core Banking API": """\
openapi: 3.0.0
info:
  title: Core Banking API
  version: 3.0.0
  description: >
    ISO 20022-aligned REST API for retail banking operations including
    account management, fund transfers, and transaction history.
  x-regulation: PCI-DSS v4.0, RBI Guidelines

servers:
  - url: https://api.bank.example.com/v3

security:
  - oauth2: [accounts:read, transactions:write]

tags:
  - name: accounts
  - name: transfers
  - name: transactions

paths:
  /accounts/{accountId}:
    get:
      tags: [accounts]
      summary: Get account details
      parameters:
        - name: accountId
          in: path
          required: true
          schema:
            type: string
            pattern: '^[0-9]{9,18}$'
      responses:
        '200':
          description: Account details
        '404':
          description: Account not found

  /accounts/{accountId}/balance:
    get:
      tags: [accounts]
      summary: Get real-time balance
      parameters:
        - name: accountId
          in: path
          required: true
          schema:
            type: string
      responses:
        '200':
          description: Current balance

  /transfers:
    post:
      tags: [transfers]
      summary: Initiate fund transfer (NEFT/IMPS/RTGS)
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/TransferRequest'
      responses:
        '202':
          description: Transfer queued
        '400':
          description: Insufficient funds or invalid IFSC
        '422':
          description: Daily limit exceeded

  /accounts/{accountId}/transactions:
    get:
      tags: [transactions]
      summary: Paginated transaction history
      parameters:
        - name: accountId
          in: path
          required: true
          schema:
            type: string
        - name: from
          in: query
          schema:
            type: string
            format: date
        - name: to
          in: query
          schema:
            type: string
            format: date
        - name: page
          in: query
          schema:
            type: integer
            minimum: 1
            default: 1
        - name: pageSize
          in: query
          schema:
            type: integer
            minimum: 10
            maximum: 100
            default: 20
      responses:
        '200':
          description: Paginated transactions

components:
  securitySchemes:
    oauth2:
      type: oauth2
      flows:
        clientCredentials:
          tokenUrl: https://auth.bank.example.com/token
          scopes:
            accounts:read: Read account data
            transactions:write: Initiate transactions
  schemas:
    TransferRequest:
      type: object
      required: [fromAccount, toAccount, amount, currency, transferMode]
      properties:
        fromAccount:
          type: string
          pattern: '^[0-9]{9,18}$'
        toAccount:
          type: string
          pattern: '^[0-9]{9,18}$'
        amount:
          type: number
          minimum: 1
          maximum: 1000000
        currency:
          type: string
          enum: [INR, USD, EUR, GBP]
        transferMode:
          type: string
          enum: [NEFT, IMPS, RTGS, UPI]
        ifscCode:
          type: string
          pattern: '^[A-Z]{4}0[A-Z0-9]{6}$'
          description: Beneficiary bank IFSC code
        remarks:
          type: string
          maxLength: 140
""",

"🛒 E-Commerce — Order Management API": """\
openapi: 3.0.0
info:
  title: Order Management API
  version: 4.2.0
  description: >
    High-throughput e-commerce order lifecycle API handling order creation,
    payment processing, fulfilment, and returns. Supports multi-vendor marketplaces.

servers:
  - url: https://api.shop.example.com/v4

tags:
  - name: orders
  - name: cart
  - name: returns

paths:
  /cart/{userId}:
    get:
      tags: [cart]
      summary: Get user cart
      parameters:
        - name: userId
          in: path
          required: true
          schema:
            type: string
      responses:
        '200':
          description: Cart contents

  /cart/{userId}/items:
    post:
      tags: [cart]
      summary: Add item to cart
      parameters:
        - name: userId
          in: path
          required: true
          schema:
            type: string
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/CartItem'
      responses:
        '200':
          description: Item added
        '409':
          description: Stock unavailable

  /orders:
    post:
      tags: [orders]
      summary: Place order from cart
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/OrderRequest'
      responses:
        '201':
          description: Order placed
        '402':
          description: Payment failed

  /orders/{orderId}:
    get:
      tags: [orders]
      summary: Track order status
      parameters:
        - name: orderId
          in: path
          required: true
          schema:
            type: string
            pattern: '^ORD-[A-Z0-9]{10}$'
      responses:
        '200':
          description: Order details and status

  /orders/{orderId}/cancel:
    post:
      tags: [orders]
      summary: Cancel an order
      parameters:
        - name: orderId
          in: path
          required: true
          schema:
            type: string
      responses:
        '200':
          description: Order cancelled
        '400':
          description: Order cannot be cancelled (already shipped)

  /returns:
    post:
      tags: [returns]
      summary: Initiate product return
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/ReturnRequest'
      responses:
        '201':
          description: Return initiated

components:
  schemas:
    CartItem:
      type: object
      required: [productId, quantity]
      properties:
        productId:
          type: string
        quantity:
          type: integer
          minimum: 1
          maximum: 100
        variantId:
          type: string
          description: Size/colour variant
    OrderRequest:
      type: object
      required: [userId, shippingAddressId, paymentMethodId]
      properties:
        userId:
          type: string
        shippingAddressId:
          type: string
        paymentMethodId:
          type: string
        promoCode:
          type: string
          maxLength: 20
    ReturnRequest:
      type: object
      required: [orderId, itemIds, reason]
      properties:
        orderId:
          type: string
        itemIds:
          type: array
          items:
            type: string
          minItems: 1
        reason:
          type: string
          enum: [damaged, wrong_item, not_as_described, changed_mind, defective]
        description:
          type: string
          maxLength: 500
""",

"🚚 Logistics — Fleet & Shipment Tracking API": """\
openapi: 3.0.0
info:
  title: Fleet & Shipment Tracking API
  version: 1.8.0
  description: >
    Real-time logistics API for shipment tracking, fleet telemetry,
    route optimization, and delivery confirmation. Used by 3PL providers.

servers:
  - url: https://api.logistics.example.com/v1

tags:
  - name: shipments
  - name: fleet
  - name: routes

paths:
  /shipments:
    post:
      tags: [shipments]
      summary: Create shipment
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/Shipment'
      responses:
        '201':
          description: Shipment created with AWB number

  /shipments/{awbNumber}/track:
    get:
      tags: [shipments]
      summary: Real-time shipment tracking
      parameters:
        - name: awbNumber
          in: path
          required: true
          schema:
            type: string
            pattern: '^AWB-[0-9]{12}$'
      responses:
        '200':
          description: Current tracking status and location
        '404':
          description: Shipment not found

  /fleet/vehicles:
    get:
      tags: [fleet]
      summary: List all active vehicles
      responses:
        '200':
          description: Vehicle list with telemetry

  /fleet/vehicles/{vehicleId}/telemetry:
    get:
      tags: [fleet]
      summary: Get live vehicle telemetry
      parameters:
        - name: vehicleId
          in: path
          required: true
          schema:
            type: string
      responses:
        '200':
          description: GPS location, speed, fuel, engine status

  /routes/optimize:
    post:
      tags: [routes]
      summary: Get optimized delivery route
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/RouteRequest'
      responses:
        '200':
          description: Optimized stop sequence with ETA

components:
  schemas:
    Shipment:
      type: object
      required: [senderId, receiverId, weight, dimensions, serviceLevel]
      properties:
        senderId:
          type: string
        receiverId:
          type: string
        weight:
          type: number
          description: Weight in kilograms
          minimum: 0.1
          maximum: 30000
        dimensions:
          type: object
          properties:
            length: {type: number}
            width: {type: number}
            height: {type: number}
        serviceLevel:
          type: string
          enum: [standard, express, same_day, overnight]
        declaredValue:
          type: number
          description: Insurance declared value in INR
    RouteRequest:
      type: object
      required: [vehicleId, stops]
      properties:
        vehicleId:
          type: string
        stops:
          type: array
          minItems: 2
          items:
            type: object
            required: [lat, lng, awbNumber]
            properties:
              lat: {type: number}
              lng: {type: number}
              awbNumber: {type: string}
""",

"🌡️ IoT — Smart Sensor Data API": """\
openapi: 3.0.0
info:
  title: IoT Smart Sensor Platform API
  version: 2.0.0
  description: >
    REST API for industrial IoT sensor data ingestion, device management,
    alerting, and time-series analytics. Used in manufacturing, utilities, and smart buildings.

servers:
  - url: https://iot-platform.example.com/api/v2

tags:
  - name: devices
  - name: telemetry
  - name: alerts

paths:
  /devices:
    get:
      tags: [devices]
      summary: List registered devices
      parameters:
        - name: type
          in: query
          schema:
            type: string
            enum: [temperature, humidity, pressure, vibration, power_meter, gas_detector]
        - name: status
          in: query
          schema:
            type: string
            enum: [online, offline, maintenance]
      responses:
        '200':
          description: Device list

    post:
      tags: [devices]
      summary: Register a new IoT device
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/Device'
      responses:
        '201':
          description: Device registered with provisioning token

  /devices/{deviceId}/telemetry:
    post:
      tags: [telemetry]
      summary: Ingest telemetry reading from device
      parameters:
        - name: deviceId
          in: path
          required: true
          schema:
            type: string
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/TelemetryReading'
      responses:
        '204':
          description: Reading accepted
        '429':
          description: Rate limit exceeded

  /devices/{deviceId}/telemetry/history:
    get:
      tags: [telemetry]
      summary: Query historical readings
      parameters:
        - name: deviceId
          in: path
          required: true
          schema:
            type: string
        - name: from
          in: query
          required: true
          schema:
            type: string
            format: date-time
        - name: to
          in: query
          required: true
          schema:
            type: string
            format: date-time
        - name: aggregation
          in: query
          schema:
            type: string
            enum: [raw, avg_1m, avg_5m, avg_1h, avg_1d]
      responses:
        '200':
          description: Time-series data

  /alerts:
    get:
      tags: [alerts]
      summary: List active alerts
      responses:
        '200':
          description: Active alert list

components:
  schemas:
    Device:
      type: object
      required: [deviceId, type, location]
      properties:
        deviceId:
          type: string
          pattern: '^DEV-[A-F0-9]{16}$'
        type:
          type: string
          enum: [temperature, humidity, pressure, vibration, power_meter, gas_detector]
        location:
          type: object
          required: [facility, zone]
          properties:
            facility: {type: string}
            zone: {type: string}
            lat: {type: number}
            lng: {type: number}
        firmwareVersion:
          type: string
    TelemetryReading:
      type: object
      required: [timestamp, value, unit]
      properties:
        timestamp:
          type: string
          format: date-time
        value:
          type: number
        unit:
          type: string
          enum: [celsius, fahrenheit, percent, kpa, g, kwh, ppm]
        quality:
          type: string
          enum: [good, uncertain, bad]
          default: good
""",

"👥 HR — Human Resources API": """\
openapi: 3.0.0
info:
  title: Human Resources Management API
  version: 3.1.0
  description: >
    Enterprise HRMS API covering employee lifecycle, payroll, leave management,
    performance reviews, and recruitment. Compliant with GDPR and Indian labour laws.

servers:
  - url: https://hrms.example.com/api/v3

tags:
  - name: employees
  - name: leaves
  - name: payroll

paths:
  /employees:
    get:
      tags: [employees]
      summary: Search employees
      parameters:
        - name: department
          in: query
          schema:
            type: string
        - name: status
          in: query
          schema:
            type: string
            enum: [active, on_leave, resigned, terminated]
      responses:
        '200':
          description: Employee list

    post:
      tags: [employees]
      summary: Onboard new employee
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/Employee'
      responses:
        '201':
          description: Employee onboarded with ID

  /employees/{empId}:
    get:
      tags: [employees]
      summary: Get employee profile
      parameters:
        - name: empId
          in: path
          required: true
          schema:
            type: string
            pattern: '^EMP-[0-9]{6}$'
      responses:
        '200':
          description: Employee profile
        '404':
          description: Employee not found

  /employees/{empId}/leaves:
    post:
      tags: [leaves]
      summary: Apply for leave
      parameters:
        - name: empId
          in: path
          required: true
          schema:
            type: string
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/LeaveRequest'
      responses:
        '201':
          description: Leave application submitted
        '400':
          description: Insufficient leave balance

  /employees/{empId}/payslips/{month}:
    get:
      tags: [payroll]
      summary: Download monthly payslip
      parameters:
        - name: empId
          in: path
          required: true
          schema:
            type: string
        - name: month
          in: path
          required: true
          schema:
            type: string
            pattern: '^\\d{4}-(0[1-9]|1[0-2])$'
      responses:
        '200':
          description: Payslip PDF or JSON
        '404':
          description: Payslip not found

components:
  schemas:
    Employee:
      type: object
      required: [firstName, lastName, email, department, designation, joiningDate]
      properties:
        firstName: {type: string, minLength: 1}
        lastName: {type: string, minLength: 1}
        email: {type: string, format: email}
        phone: {type: string, pattern: '^\\+91[6-9]\\d{9}$'}
        department: {type: string}
        designation: {type: string}
        joiningDate: {type: string, format: date}
        employmentType:
          type: string
          enum: [full_time, part_time, contract, intern]
        ctc:
          type: number
          description: Annual CTC in INR
    LeaveRequest:
      type: object
      required: [leaveType, startDate, endDate, reason]
      properties:
        leaveType:
          type: string
          enum: [annual, sick, maternity, paternity, casual, unpaid]
        startDate: {type: string, format: date}
        endDate: {type: string, format: date}
        reason: {type: string, maxLength: 500}
""",

"🏛️ Government — Citizen Services API": """\
openapi: 3.0.0
info:
  title: Citizen Services Portal API
  version: 1.5.0
  description: >
    Unified API for digital government services including birth/death certificates,
    land records, grievance redressal, and benefits distribution. Aligned with MeitY standards.
  x-authority: Ministry of Electronics and Information Technology

servers:
  - url: https://services.gov.example.in/api/v1

tags:
  - name: documents
  - name: grievances
  - name: benefits

paths:
  /citizens/{aadhaarHash}/documents:
    get:
      tags: [documents]
      summary: List issued documents for citizen
      parameters:
        - name: aadhaarHash
          in: path
          required: true
          schema:
            type: string
            description: SHA-256 hash of Aadhaar number
      responses:
        '200':
          description: List of issued certificates

  /documents/birth-certificate/apply:
    post:
      tags: [documents]
      summary: Apply for birth certificate
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/BirthCertificateApplication'
      responses:
        '202':
          description: Application accepted with reference number

  /grievances:
    post:
      tags: [grievances]
      summary: Submit a grievance
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/Grievance'
      responses:
        '201':
          description: Grievance registered

  /grievances/{referenceId}:
    get:
      tags: [grievances]
      summary: Track grievance status
      parameters:
        - name: referenceId
          in: path
          required: true
          schema:
            type: string
      responses:
        '200':
          description: Grievance status and remarks

  /benefits/schemes:
    get:
      tags: [benefits]
      summary: List available government welfare schemes
      parameters:
        - name: state
          in: query
          schema:
            type: string
        - name: category
          in: query
          schema:
            type: string
            enum: [agriculture, education, health, housing, employment]
      responses:
        '200':
          description: Eligible schemes

components:
  schemas:
    BirthCertificateApplication:
      type: object
      required: [childName, dateOfBirth, placeOfBirth, fatherName, motherName, hospitalId]
      properties:
        childName: {type: string}
        dateOfBirth: {type: string, format: date}
        placeOfBirth: {type: string}
        fatherName: {type: string}
        motherName: {type: string}
        hospitalId: {type: string}
        addressProof: {type: string, description: Base64 encoded document}
    Grievance:
      type: object
      required: [citizenId, department, category, description]
      properties:
        citizenId: {type: string}
        department: {type: string}
        category:
          type: string
          enum: [road, water, electricity, sanitation, law_order, other]
        description: {type: string, maxLength: 1000}
        location: {type: string}
        attachments:
          type: array
          items: {type: string, format: uri}
          maxItems: 5
""",

"📡 Telecom — Network & Subscription API": """\
openapi: 3.0.0
info:
  title: Telecom Network Services API
  version: 5.0.0
  description: >
    Carrier-grade API for subscriber management, plan provisioning, data usage,
    roaming services, and network quality reporting. Aligned with TM Forum Open API standards.

servers:
  - url: https://api.telecom.example.com/v5

tags:
  - name: subscribers
  - name: plans
  - name: usage

paths:
  /subscribers/{msisdn}:
    get:
      tags: [subscribers]
      summary: Get subscriber profile
      parameters:
        - name: msisdn
          in: path
          required: true
          schema:
            type: string
            pattern: '^\\+91[6-9]\\d{9}$'
      responses:
        '200':
          description: Subscriber profile
        '404':
          description: Number not found

  /subscribers/{msisdn}/plan:
    put:
      tags: [plans]
      summary: Change subscriber plan
      parameters:
        - name: msisdn
          in: path
          required: true
          schema:
            type: string
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/PlanChangeRequest'
      responses:
        '200':
          description: Plan changed
        '402':
          description: Payment required

  /subscribers/{msisdn}/usage:
    get:
      tags: [usage]
      summary: Get current billing cycle usage
      parameters:
        - name: msisdn
          in: path
          required: true
          schema:
            type: string
        - name: type
          in: query
          schema:
            type: string
            enum: [data, voice, sms, all]
      responses:
        '200':
          description: Usage summary

  /plans:
    get:
      tags: [plans]
      summary: List available plans
      parameters:
        - name: type
          in: query
          schema:
            type: string
            enum: [prepaid, postpaid, enterprise]
      responses:
        '200':
          description: Available plans

components:
  schemas:
    PlanChangeRequest:
      type: object
      required: [planCode, effectiveFrom]
      properties:
        planCode:
          type: string
          pattern: '^[A-Z]{2}\\d{3}[A-Z]$'
        effectiveFrom:
          type: string
          enum: [immediate, next_cycle]
        paymentMethodId:
          type: string
""",

"🔒 Insurance — Policy Management API": """\
openapi: 3.0.0
info:
  title: Insurance Policy Management API
  version: 2.3.0
  description: >
    End-to-end insurance API for policy issuance, premium computation,
    claims submission, and document management. Compliant with IRDAI regulations.
  x-regulation: IRDAI Digital Guidelines 2023

servers:
  - url: https://api.insure.example.com/v2

tags:
  - name: policies
  - name: claims
  - name: premiums

paths:
  /policies:
    post:
      tags: [policies]
      summary: Issue new policy
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/PolicyApplication'
      responses:
        '201':
          description: Policy issued with policy number
        '400':
          description: Underwriting rejected

  /policies/{policyNumber}:
    get:
      tags: [policies]
      summary: Get policy details
      parameters:
        - name: policyNumber
          in: path
          required: true
          schema:
            type: string
            pattern: '^POL-[A-Z]{2}\\d{10}$'
      responses:
        '200':
          description: Policy details

  /policies/{policyNumber}/renew:
    post:
      tags: [policies]
      summary: Renew expiring policy
      parameters:
        - name: policyNumber
          in: path
          required: true
          schema:
            type: string
      responses:
        '200':
          description: Renewal confirmed

  /claims:
    post:
      tags: [claims]
      summary: Lodge an insurance claim
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/ClaimRequest'
      responses:
        '201':
          description: Claim registered
        '409':
          description: Duplicate claim detected

  /claims/{claimId}/status:
    get:
      tags: [claims]
      summary: Track claim status
      parameters:
        - name: claimId
          in: path
          required: true
          schema:
            type: string
      responses:
        '200':
          description: Claim status and remarks

  /premiums/calculate:
    post:
      tags: [premiums]
      summary: Calculate premium quote
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/PremiumQuoteRequest'
      responses:
        '200':
          description: Premium quote

components:
  schemas:
    PolicyApplication:
      type: object
      required: [insuredName, productCode, sumInsured, startDate, endDate]
      properties:
        insuredName: {type: string}
        productCode:
          type: string
          enum: [HEALTH_IND, HEALTH_FAM, VEHICLE_2W, VEHICLE_4W, LIFE_TERM, HOME]
        sumInsured:
          type: number
          minimum: 100000
        startDate: {type: string, format: date}
        endDate: {type: string, format: date}
        nominees:
          type: array
          items:
            type: object
            required: [name, relationship, share]
            properties:
              name: {type: string}
              relationship: {type: string, enum: [spouse, child, parent, sibling]}
              share: {type: integer, minimum: 1, maximum: 100}
    ClaimRequest:
      type: object
      required: [policyNumber, incidentDate, claimType, description]
      properties:
        policyNumber: {type: string}
        incidentDate: {type: string, format: date}
        claimType:
          type: string
          enum: [hospitalization, accident, theft, natural_disaster, death]
        description: {type: string, maxLength: 2000}
        estimatedAmount: {type: number}
        documents:
          type: array
          items: {type: string, format: uri}
    PremiumQuoteRequest:
      type: object
      required: [productCode, sumInsured, age, tenure]
      properties:
        productCode: {type: string}
        sumInsured: {type: number}
        age: {type: integer, minimum: 18, maximum: 80}
        tenure: {type: integer, description: Policy term in years, minimum: 1, maximum: 30}
        hasPreExistingCondition: {type: boolean, default: false}
""",

"☁️ SaaS — Multi-Tenant Platform API": """\
openapi: 3.0.0
info:
  title: SaaS Platform API
  version: 1.0.0
  description: >
    Multi-tenant B2B SaaS platform API covering workspace management, user roles,
    billing, webhooks, and audit logs. Follows REST maturity level 3.

servers:
  - url: https://api.saasplatform.example.com/v1

security:
  - apiKey: []

tags:
  - name: workspaces
  - name: users
  - name: billing
  - name: webhooks

paths:
  /workspaces:
    post:
      tags: [workspaces]
      summary: Create new workspace (tenant)
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/Workspace'
      responses:
        '201':
          description: Workspace created

  /workspaces/{workspaceId}/users:
    get:
      tags: [users]
      summary: List workspace members
      parameters:
        - name: workspaceId
          in: path
          required: true
          schema:
            type: string
        - name: role
          in: query
          schema:
            type: string
            enum: [owner, admin, editor, viewer]
      responses:
        '200':
          description: Member list

    post:
      tags: [users]
      summary: Invite user to workspace
      parameters:
        - name: workspaceId
          in: path
          required: true
          schema:
            type: string
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/UserInvite'
      responses:
        '201':
          description: Invitation sent
        '409':
          description: User already a member

  /workspaces/{workspaceId}/billing:
    get:
      tags: [billing]
      summary: Get billing status and invoices
      parameters:
        - name: workspaceId
          in: path
          required: true
          schema:
            type: string
      responses:
        '200':
          description: Billing details

  /webhooks:
    post:
      tags: [webhooks]
      summary: Register webhook endpoint
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/WebhookRegistration'
      responses:
        '201':
          description: Webhook registered

  /workspaces/{workspaceId}/audit-logs:
    get:
      tags: [workspaces]
      summary: Retrieve audit trail
      parameters:
        - name: workspaceId
          in: path
          required: true
          schema:
            type: string
        - name: from
          in: query
          schema:
            type: string
            format: date-time
        - name: action
          in: query
          schema:
            type: string
      responses:
        '200':
          description: Audit log entries

components:
  securitySchemes:
    apiKey:
      type: apiKey
      in: header
      name: X-API-Key
  schemas:
    Workspace:
      type: object
      required: [name, plan, ownerEmail]
      properties:
        name: {type: string, minLength: 3, maxLength: 64}
        plan:
          type: string
          enum: [starter, professional, enterprise]
        ownerEmail: {type: string, format: email}
        domain:
          type: string
          description: Custom domain for SSO
        ssoProvider:
          type: string
          enum: [okta, azure_ad, google_workspace, saml]
    UserInvite:
      type: object
      required: [email, role]
      properties:
        email: {type: string, format: email}
        role:
          type: string
          enum: [admin, editor, viewer]
        message: {type: string, maxLength: 300}
    WebhookRegistration:
      type: object
      required: [url, events]
      properties:
        url:
          type: string
          format: uri
          description: HTTPS endpoint to receive events
        events:
          type: array
          items:
            type: string
            enum: [user.created, user.deleted, payment.success, payment.failed, workspace.updated]
          minItems: 1
        secret:
          type: string
          description: HMAC signing secret for payload verification
"""

}

INDUSTRY_DESCRIPTIONS = {
    "🏥 Healthcare — Patient Records API":   "HL7 FHIR R4 compliant, HIPAA-safe patient records and appointment scheduling.",
    "🏦 Banking — Core Banking API":         "ISO 20022 aligned, PCI-DSS compliant retail banking with NEFT/IMPS/RTGS/UPI.",
    "🛒 E-Commerce — Order Management API":  "High-throughput order lifecycle, cart, returns, and multi-vendor marketplace.",
    "🚚 Logistics — Fleet & Shipment Tracking API": "Real-time shipment tracking, fleet telemetry, and AI route optimization.",
    "🌡️ IoT — Smart Sensor Data API":       "Industrial IoT sensor ingest, device management, alerting, and time-series analytics.",
    "👥 HR — Human Resources API":           "GDPR-compliant HRMS covering payroll, leaves, and employee lifecycle.",
    "🏛️ Government — Citizen Services API": "MeitY-aligned Aadhaar-backed digital services for documents, grievances, and welfare.",
    "📡 Telecom — Network & Subscription API": "TM Forum Open API-aligned subscriber management, plan provisioning, and usage.",
    "🔒 Insurance — Policy Management API":  "IRDAI-compliant policy issuance, claims, and premium calculation.",
    "☁️ SaaS — Multi-Tenant Platform API":   "Multi-tenant B2B SaaS workspace management, billing, webhooks, and audit trails.",
}



def load_preset(choice):
    """Returns the raw YAML string for the chosen industry preset."""
    raw_yaml = SAMPLES.get(choice, list(SAMPLES.values())[0])
    desc = INDUSTRY_DESCRIPTIONS.get(choice, "")
    status_msg = f"ℹ️ **{choice}**\n\n{desc}\n\n*Loaded {len(raw_yaml.splitlines())} lines of YAML. Edit freely, then click Start Evolution.*"
    return raw_yaml, gr.update(value=status_msg, visible=True)

def validate_and_preview(file_obj):
    """Called when user uploads a file. Returns (spec_text, validation_msg)."""
    if file_obj is None:
        return "", gr.update(value="", visible=False)

    path = file_obj if isinstance(file_obj, str) else file_obj.name
    try:
        with open(path, 'r', encoding='utf-8') as f:
            content = f.read()

        # Parse
        ext = os.path.splitext(path)[-1].lower()
        if ext == '.json' or content.strip().startswith('{'):
            parsed = json.loads(content)
            display = yaml.dump(parsed, default_flow_style=False, sort_keys=False)
            fmt = 'JSON'
        else:
            parsed = yaml.safe_load(content)
            display = content  # keep original YAML formatting
            fmt = 'YAML'

        # Validate required OAS fields
        errors = []
        if 'openapi' not in parsed:
            errors.append('Missing `openapi` version field')
        if 'info' not in parsed:
            errors.append('Missing `info` object')
        if 'paths' not in parsed:
            errors.append('Missing `paths` object')

        endpoint_count = len(parsed.get('paths', {}))
        schema_count = len(parsed.get('components', {}).get('schemas', {}))

        if errors:
            status = (
                f"⚠️ **Loaded ({fmt})** — {len(errors)} validation issue(s) found:\n\n"
                + '\n'.join(f'- {e}' for e in errors)
                + '\n\nYou can still run evolution — agents will try to fix these issues.'
            )
        else:
            status = (
                f"✅ **Valid OpenAPI 3.0 spec loaded ({fmt})**\n\n"
                f"- 🛣️ **{endpoint_count}** path(s) found\n"
                f"- 🧩 **{schema_count}** schema(s) found\n"
                f"- Ready for evolution!"
            )

        return display, gr.update(value=status, visible=True)

    except Exception as e:
        return "", gr.update(
            value=f"❌ **Failed to parse file**\n\n```\n{str(e)}\n```\n\nPlease upload a valid .json or .yaml file.",
            visible=True
        )

def generate_docs_html(spec_text_or_dict) -> str:
    """Convert an OpenAPI spec (YAML string or dict) into rich HTML documentation."""
    try:
        if isinstance(spec_text_or_dict, str):
            txt = spec_text_or_dict.strip()
            if not txt:
                return "<p style='color:#94a3b8;padding:20px'>No spec loaded yet. Load a preset or upload a file.</p>"
            spec = json.loads(txt) if txt.startswith('{') else yaml.safe_load(txt)
        else:
            spec = spec_text_or_dict
        if not spec or not isinstance(spec, dict):
            return "<p style='color:#f87171;padding:20px'>Could not parse specification.</p>"
    except Exception as e:
        return f"<p style='color:#f87171;padding:20px'>Parse error: {e}</p>"

    info = spec.get('info', {})
    servers = spec.get('servers', [])
    paths = spec.get('paths', {})
    schemas = spec.get('components', {}).get('schemas', {})
    security_schemes = spec.get('components', {}).get('securitySchemes', {})
    tags_desc = {t['name']: t.get('description', '') for t in spec.get('tags', []) if 'name' in t}

    METHOD_COLORS = {
        'get':    ('#22c55e', '#052e16'), 'post':   ('#3b82f6', '#0c1a3a'),
        'put':    ('#f59e0b', '#1c0a00'), 'patch':  ('#a78bfa', '#1e0a3c'),
        'delete': ('#ef4444', '#1c0a0a'), 'options': ('#94a3b8', '#0f1623'),
    }

    def esc(s): return str(s).replace('<', '&lt;').replace('>', '&gt;') if s else ''
    def fmt_schema(s, depth=0):
        if not isinstance(s, dict): return esc(str(s))
        out = []
        stype = s.get('type', 'object')
        if '$ref' in s:
            ref = s['$ref'].split('/')[-1]
            out.append(f"<a href='#schema-{ref}' style='color:#a78bfa'>&#36;ref: {esc(ref)}</a>")
        elif stype == 'array':
            items = s.get('items', {})
            out.append(f"array of {fmt_schema(items, depth)}")
        elif stype == 'object':
            props = s.get('properties', {})
            if props:
                out.append('<span style="color:#64748b">{</span>')
                for pk, pv in props.items():
                    req = pk in s.get('required', [])
                    req_badge = "<span style='color:#f59e0b;font-size:0.7rem;margin-left:4px'>required</span>" if req else ""
                    out.append(f"<div style='margin-left:16px;margin-top:2px'>"
                               f"<span style='color:#7dd3fc'>{esc(pk)}</span>{req_badge}: "
                               f"<span style='color:#94a3b8'>{fmt_schema(pv, depth+1)}</span></div>")
                out.append('<span style="color:#64748b">}</span>')
            else:
                out.append('<span style="color:#94a3b8">object</span>')
        else:
            detail_parts = [f"<b style='color:#e2e8f0'>{esc(stype)}</b>"]
            for k in ('format', 'pattern', 'enum', 'minimum', 'maximum', 'minLength', 'maxLength', 'default', 'example'):
                if k in s:
                    v = s[k]
                    detail_parts.append(f"<span style='color:#64748b'>{k}:</span><span style='color:#fbbf24'>{esc(str(v))}</span>")
            out.append(' &nbsp; '.join(detail_parts))
        if 'description' in s and depth == 0:
            out.append(f"<div style='color:#64748b;font-size:0.8rem;margin-top:2px;font-style:italic'>{esc(s['description'])}</div>")
        return ''.join(out)

    # ─── Header ───────────────────────────────────────────────────────────────
    version = info.get('version', '')
    oas_ver = spec.get('openapi', '')
    regulation = spec.get('x-regulation', '')
    reg_badge = f"<span style='background:#7c3aed;color:white;padding:2px 8px;border-radius:4px;font-size:0.75rem'>{esc(regulation)}</span>" if regulation else ""
    server_url = servers[0].get('url', '') if servers else ''
    server_desc = servers[0].get('description', '') if servers else ''

    html = f"""
<div style='font-family:Inter,sans-serif;color:#e2e8f0;padding:4px;line-height:1.6'>
  <div style='background:linear-gradient(135deg,#1e1b4b,#312e81);border-radius:12px;padding:20px 24px;margin-bottom:20px'>
    <div style='display:flex;align-items:center;gap:12px;flex-wrap:wrap'>
      <div>
        <h2 style='margin:0;font-size:1.5rem;color:white'>{esc(info.get('title','Untitled API'))}</h2>
        <div style='color:#a5b4fc;font-size:0.9rem;margin-top:4px'>{esc(info.get('description',''))}</div>
      </div>
      <div style='margin-left:auto;text-align:right'>
        <span style='background:#4f46e5;color:white;padding:3px 10px;border-radius:6px;font-size:0.8rem;font-weight:600'>v{esc(version)}</span>
        &nbsp;<span style='background:#0f172a;color:#94a3b8;padding:3px 10px;border-radius:6px;font-size:0.8rem'>OAS {esc(oas_ver)}</span>
        {'&nbsp;' + reg_badge if reg_badge else ''}
      </div>
    </div>
    {'<div style="margin-top:10px;color:#64748b;font-size:0.85rem">🌐 Server: <code style="color:#a78bfa">' + esc(server_url) + '</code>' + (f' &mdash; {esc(server_desc)}' if server_desc else '') + '</div>' if server_url else ''}
  </div>"""

    # ─── Contact / License ────────────────────────────────────────────────────
    contact = info.get('contact', {})
    license_info = info.get('license', {})
    if contact or license_info:
        html += "<div style='display:flex;gap:12px;margin-bottom:16px;flex-wrap:wrap'>"
        if contact:
            html += (f"<div style='background:#0f172a;border:1px solid #1e293b;border-radius:8px;padding:10px 14px;font-size:0.85rem'>"
                     f"📧 <b style='color:#7dd3fc'>{esc(contact.get('name',''))}</b> &mdash; {esc(contact.get('email',''))}</div>")
        if license_info:
            html += (f"<div style='background:#0f172a;border:1px solid #1e293b;border-radius:8px;padding:10px 14px;font-size:0.85rem'>"
                     f"⚖️ <span style='color:#94a3b8'>{esc(license_info.get('name',''))}</span></div>")
        html += "</div>"

    # ─── Security Schemes ────────────────────────────────────────────────────
    if security_schemes:
        html += "<div style='background:#0f172a;border:1px solid #1e293b;border-radius:10px;padding:14px 18px;margin-bottom:18px'>"
        html += "<h4 style='margin:0 0 10px;color:#a78bfa'>🔒 Security Schemes</h4>"
        for sname, sdef in security_schemes.items():
            stype = sdef.get('type', '')
            html += (f"<div style='margin-bottom:6px'><span style='color:#7dd3fc;font-weight:600'>{esc(sname)}</span> &nbsp;"
                     f"<span style='background:#1e293b;padding:2px 8px;border-radius:4px;font-size:0.78rem;color:#94a3b8'>{esc(stype)}</span>"
                     f" &nbsp; <span style='color:#64748b;font-size:0.83rem'>{esc(sdef.get('scheme',''))} {esc(sdef.get('bearerFormat',''))}</span></div>")
        html += "</div>"

    # ─── Endpoints ───────────────────────────────────────────────────────────
    html += "<h3 style='color:#e2e8f0;border-bottom:1px solid #1e293b;padding-bottom:8px;margin-bottom:14px'>🛣️ Endpoints</h3>"

    for path, path_item in paths.items():
        for method, op in path_item.items():
            if not isinstance(op, dict):
                continue
            bg, fg = METHOD_COLORS.get(method, ('#6b7280', '#0f172a'))
            summary = op.get('summary', '')
            op_desc = op.get('description', '')
            op_tags = op.get('tags', [])
            params = op.get('parameters', [])
            req_body = op.get('requestBody', {})
            responses = op.get('responses', {})
            deprecated = op.get('deprecated', False)

            dep_badge = "<span style='background:#ef4444;color:white;padding:1px 6px;border-radius:4px;font-size:0.7rem;margin-left:8px'>DEPRECATED</span>" if deprecated else ""

            html += f"""<div style='border:1px solid #1e293b;border-radius:10px;margin-bottom:12px;overflow:hidden'>
  <div style='display:flex;align-items:center;gap:12px;padding:12px 16px;background:#0d1117;cursor:pointer'>
    <span style='background:{bg};color:{fg};font-weight:700;padding:3px 10px;border-radius:6px;font-size:0.8rem;text-transform:uppercase;min-width:52px;text-align:center;flex-shrink:0'>{method}</span>
    <code style='color:#7dd3fc;font-size:0.9rem;flex:1'>{esc(path)}</code>
    <span style='color:#e2e8f0;font-size:0.9rem'>{esc(summary)}</span>{dep_badge}"""

            if op_tags:
                for t in op_tags:
                    html += f"<span style='background:#1e293b;color:#a5b4fc;padding:2px 8px;border-radius:4px;font-size:0.75rem;margin-left:4px'>{esc(t)}</span>"
            html += "</div>"

            body_parts = []
            if op_desc:
                body_parts.append(f"<div style='color:#94a3b8;font-size:0.85rem;margin-bottom:10px;font-style:italic'>{esc(op_desc)}</div>")

            if params:
                body_parts.append("<h5 style='margin:0 0 6px;color:#a5b4fc;font-size:0.85rem'>Parameters</h5>")
                body_parts.append("<table style='width:100%;border-collapse:collapse;font-size:0.83rem'>")
                body_parts.append("<tr style='color:#64748b;text-align:left'><th style='padding:4px 8px'>Name</th><th>In</th><th>Type</th><th>Required</th><th>Description</th></tr>")
                for p in params:
                    if not isinstance(p, dict): continue
                    pschema = p.get('schema', {})
                    req_cell = "<span style='color:#22c55e'>&#10003;</span>" if p.get('required') else "<span style='color:#64748b'>-</span>"
                    body_parts.append(
                        f"<tr style='border-top:1px solid #1e293b'>"
                        f"<td style='padding:5px 8px;color:#7dd3fc;font-weight:600'>{esc(p.get('name',''))}</td>"
                        f"<td style='color:#94a3b8'><code style='background:#0f172a;padding:1px 5px;border-radius:3px'>{esc(p.get('in',''))}</code></td>"
                        f"<td style='color:#fbbf24'>{fmt_schema(pschema)}</td>"
                        f"<td>{req_cell}</td>"
                        f"<td style='color:#94a3b8;font-size:0.8rem'>{esc(p.get('description',''))}</td></tr>"
                    )
                body_parts.append("</table>")

            if req_body:
                body_parts.append("<h5 style='margin:10px 0 6px;color:#a5b4fc;font-size:0.85rem'>Request Body</h5>")
                for media_type, media_obj in req_body.get('content', {}).items():
                    schema = media_obj.get('schema', {})
                    body_parts.append(f"<div style='background:#020617;border-radius:6px;padding:10px;font-size:0.82rem;font-family:monospace'>{fmt_schema(schema)}</div>")

            if responses:
                body_parts.append("<h5 style='margin:10px 0 6px;color:#a5b4fc;font-size:0.85rem'>Responses</h5>")
                for code, resp in responses.items():
                    if not isinstance(resp, dict): continue
                    code_str = str(code)
                    if code_str.startswith('2'):
                        code_color = '#22c55e'
                    elif code_str.startswith('4'):
                        code_color = '#f59e0b'
                    elif code_str.startswith('5'):
                        code_color = '#ef4444'
                    else:
                        code_color = '#94a3b8'
                    body_parts.append(
                        f"<div style='display:flex;align-items:center;gap:10px;margin-bottom:4px'>"
                        f"<span style='background:{code_color}22;color:{code_color};border:1px solid {code_color}44;padding:2px 10px;border-radius:5px;font-weight:700;font-size:0.82rem;min-width:44px;text-align:center'>{esc(code_str)}</span>"
                        f"<span style='color:#94a3b8;font-size:0.85rem'>{esc(resp.get('description',''))}</span></div>"
                    )

            html += f"<div style='padding:12px 16px;background:#0a0f1a'>{''.join(body_parts)}</div>"
            html += "</div>"

    # ─── Schemas ─────────────────────────────────────────────────────────────
    if schemas:
        html += "<h3 style='color:#e2e8f0;border-bottom:1px solid #1e293b;padding-bottom:8px;margin:24px 0 14px'>🧩 Schemas</h3>"
        for sname, sdef in schemas.items():
            html += f"""
<div id='schema-{esc(sname)}' style='border:1px solid #1e293b;border-radius:10px;margin-bottom:10px;overflow:hidden'>
  <div style='background:#0d1117;padding:10px 16px;display:flex;justify-content:space-between;align-items:center'>
    <span style='font-weight:700;color:#a78bfa;font-size:1rem'>{esc(sname)}</span>
    <span style='color:#64748b;font-size:0.8rem;font-family:monospace'>{esc(sdef.get('type','object'))}</span>
  </div>
  <div style='padding:12px 16px;background:#0a0f1a;font-family:monospace;font-size:0.85rem'>{fmt_schema(sdef)}</div>
</div>"""

    html += "</div>"
    return html

def preview_docs(spec_text):
    """Triggered by the Preview Docs button."""
    return generate_docs_html(spec_text)

def draw_fitness_chart(fitness_history):
    if not fitness_history:
        return None
    gens = list(range(len(fitness_history)))
    plt.rcParams.update({
        'figure.facecolor': '#020617', 'axes.facecolor': '#0d1117',
        'text.color': '#94a3b8', 'axes.labelcolor': '#94a3b8',
        'xtick.color': '#64748b', 'ytick.color': '#64748b', 'grid.color': '#1e293b',
    })
    fig, ax = plt.subplots(figsize=(9, 4))
    ax.fill_between(gens, fitness_history, alpha=0.15, color='#7c3aed')
    ax.plot(gens, fitness_history, marker='o', color='#a78bfa', linewidth=2.5,
            markersize=9, markerfacecolor='#7c3aed', markeredgecolor='#c4b5fd', markeredgewidth=1.5)
    for i, val in enumerate(fitness_history):
        ax.annotate(f'{val}', xy=(i, val), xytext=(0, 10),
                    textcoords='offset points', ha='center',
                    fontsize=9, color='#c4b5fd', fontweight='600')
    ax.set_title("\U0001f4c8 API Evolution \u2014 Fitness Over Generations",
                 fontsize=13, fontweight='bold', color='#e2e8f0', pad=14)
    ax.set_xlabel("Generation"); ax.set_ylabel("Fitness Score")
    ax.grid(True, linestyle='--', alpha=0.4)
    for spine in ['top', 'right']:
        ax.spines[spine].set_visible(False)
    for spine in ['left', 'bottom']:
        ax.spines[spine].set_color('#1e293b')
    plt.tight_layout()
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".png")
    plt.savefig(tmp.name, format='png', dpi=110, bbox_inches='tight')
    plt.close()
    return tmp.name

def evolve_ui(text_input, file_input, progress=gr.Progress(track_tqdm=True)):
    os.makedirs("exports", exist_ok=True)
    starter_spec = None
    try:
        if file_input is not None:
            with open(file_input, 'r', encoding='utf-8') as f:
                content = f.read()
            ext = os.path.splitext(str(file_input))[-1].lower()
            starter_spec = json.loads(content) if ext == '.json' or content.strip().startswith('{') else yaml.safe_load(content)
        elif text_input and text_input.strip():
            txt = text_input.strip()
            starter_spec = json.loads(txt) if txt.startswith('{') else yaml.safe_load(txt)
        else:
            with open("openapi_starter.json", "r") as f:
                starter_spec = json.load(f)
    except Exception as e:
        err = f"### \u274c Error Loading Spec\n\n```\n{str(e)}\n```\n\nPlease check your JSON or YAML syntax."
        yield err, None, None, "", ""
        return

    config = {"configurable": {"thread_id": f"ui_{int(time.time())}"}}
    inputs = {"current_spec": starter_spec}
    max_gens = 4

    log = (
        "## \u2699\ufe0f EvoContract Engine Starting\n\n"
        "> Initialising multi-agent negotiation environment...\n\n"
        "| Agent | Role |\n| :--- | :--- |\n"
        "| \U0001f916 Mutator | Proposes contract mutations |\n"
        "| \U0001f3d7\ufe0f Provider | Backend feasibility review |\n"
        "| \U0001f464 Consumer | Developer experience review |\n"
        "| \u2696\ufe0f Oracle | OpenAPI standards enforcer |\n\n"
        "---\n*Awaiting first generation...*"
    )
    init_spec_text = yaml.dump(starter_spec, default_flow_style=False, sort_keys=False)
    yield log, None, None, init_spec_text, generate_docs_html(starter_spec)

    current_img = None
    export_path = os.path.abspath(os.path.join("exports", "evolved_openapi_latest.yaml"))

    for event in evolution_app.stream(inputs, config=config, stream_mode="values"):
        gen = event.get("generation", 0)
        cycle_outs = event.get("cycle_outputs", [])
        fit_hist   = event.get("fitness_history", [])
        current_spec = event.get("current_spec", starter_spec)

        progress(gen / max_gens, desc=f"Generation {gen}/{max_gens}")
        spec_text = yaml.dump(current_spec, default_flow_style=False, sort_keys=False)
        with open(export_path, "w") as f:
            f.write(spec_text)

        if cycle_outs and gen > 0:
            latest = cycle_outs[-1]
            fitness = latest['fitness']
            patch_applied = latest['patch_applied'] != "None"
            debate = latest['debate_summary']
            badge = "\U0001f7e2" if fitness > 0 else ("\U0001f7e1" if fitness == 0 else "\U0001f534")

            result_msg = "✅ Patch applied — contract evolved." if patch_applied else "❌ Proposal rejected — spec unchanged."
            log += (
                f"\n\n---\n\n## 🧬 Generation {gen} &nbsp;&nbsp; {badge} Fitness: `{fitness}`\n\n"
                f"{debate}\n\n"
                f"**Result:** {result_msg}\n"
            )

            if fit_hist:
                current_img = draw_fitness_chart(fit_hist)

        docs_html = generate_docs_html(current_spec)
        yield log, current_img, export_path, spec_text, docs_html

    log += (
        "\n\n---\n\n## \U0001f3c6 Evolution Complete!\n\n"
        f"\u2705 **{max_gens} generations** evaluated and optimized.\n\n"
        "Download the final spec from **Step 5** below."
    )
    yield log, current_img, export_path, spec_text, generate_docs_html(current_spec)


# ─── Gradio UI ────────────────────────────────────────────────────────────────
with gr.Blocks(
    title="EvoContract Pro",
    css=CSS,
    theme=gr.themes.Base(
        primary_hue=gr.themes.colors.violet,
        neutral_hue=gr.themes.colors.slate,
    )
) as demo:

    gr.HTML("""
    <div class="hero-banner">
      <h2 style="margin:0 0 6px;color:white;font-size:1.8rem;">🧩 EvoContract Optimizer</h2>
      <p style="margin:0;color:rgba(255,255,255,0.75);font-size:1rem;">
        Multi-Agent AI that mutates, debates, and evolves your OpenAPI contracts into self-healing, robust specifications.
      </p>
    </div>""")

    with gr.Row(equal_height=False):
        with gr.Column(scale=1, min_width=340):
            with gr.Group(elem_classes="glass-card"):
                gr.HTML('<div class="step-badge"><div class="step-num">1</div><b style="color:#e2e8f0">Data Ingest</b></div>')
                gr.Markdown("Pick a preset or paste / upload your own OpenAPI spec (JSON or YAML).")
                preset_dd = gr.Dropdown(choices=list(SAMPLES.keys()), value=list(SAMPLES.keys())[0], label="📋 Quick-Start Preset")
                load_btn = gr.Button("Load Preset →", variant="secondary", size="sm")

                with gr.Tabs():
                    with gr.Tab("📋 Quick Preset"):
                        text_input = gr.Code(label="OpenAPI Spec (editable)", language="yaml", lines=16,
                                             value=load_preset(list(SAMPLES.keys())[0])[0])

                    with gr.Tab("📁 Upload File"):
                        file_input = gr.File(
                            label="Drop or click to upload your OpenAPI spec (.json / .yaml / .yml)",
                            file_types=[".json", ".yaml", ".yml"]
                        )
                        upload_status = gr.Markdown(
                            value="",
                            visible=False,
                            label="Upload Status"
                        )
                        gr.Markdown(
                            "*After upload, switch back to the **📋 Quick Preset** tab to see and edit your spec before running evolution.*",
                        )

            with gr.Group(elem_classes="glass-card"):
                gr.HTML('<div class="step-badge"><div class="step-num">2</div><b style="color:#e2e8f0">Start Evolution</b></div>')
                gr.Markdown("Click below to launch the 4-generation AI negotiation cycle.")
                start_btn = gr.Button("🚀  START EVOLUTION CYCLE", variant="primary", size="lg")
                gr.HTML('<div class="status-bar">⏱ ~2–5 min &nbsp;|&nbsp; 4 generations &nbsp;|&nbsp; 4 AI agents</div>')

        with gr.Column(scale=2):
            with gr.Group(elem_classes="glass-card"):
                gr.HTML('<div class="step-badge"><div class="step-num">3</div><b style="color:#e2e8f0">Live Review</b></div>')
                with gr.Tabs():
                    with gr.Tab("💬 Agent Debate Log"):
                        log_out = gr.Markdown(value="*Waiting for the evolution to begin...*",
                                              elem_classes="log-display")
                    with gr.Tab("📄 Spec Preview (Live)"):
                        spec_preview = gr.Code(label="Current Spec", language="yaml",
                                               interactive=False, lines=26)
                    with gr.Tab("📚 API Docs"):
                        gr.Markdown("*Live rendered documentation — updates after each generation. Click **Preview Docs** to render without running evolution.*")
                        preview_docs_btn = gr.Button("🔍 Preview Docs (current spec)", variant="secondary", size="sm")
                        docs_out = gr.HTML(value="<p style='color:#64748b;padding:20px'>Load a preset and click Preview Docs, or run evolution to see documentation.</p>")

    with gr.Row(equal_height=False):
        with gr.Column(scale=3):
            with gr.Group(elem_classes="glass-card"):
                gr.HTML('<div class="step-badge"><div class="step-num">4</div><b style="color:#e2e8f0">Fitness Analytics</b></div>')
                plot_out = gr.Image(show_label=False, container=False)

        with gr.Column(scale=1, min_width=260):
            with gr.Group(elem_classes="glass-card"):
                gr.HTML('<div class="step-badge"><div class="step-num">5</div><b style="color:#e2e8f0">Export Result</b></div>')
                gr.Markdown("Your optimized YAML is auto-saved in `exports/`. Click below to download.")
                download_btn = gr.File(label="⬇️ Download Optimized YAML", interactive=False)

    load_btn.click(fn=load_preset, inputs=preset_dd, outputs=[text_input, upload_status])
    file_input.change(fn=validate_and_preview, inputs=file_input, outputs=[text_input, upload_status])
    preview_docs_btn.click(fn=preview_docs, inputs=text_input, outputs=docs_out)
    start_btn.click(fn=evolve_ui, inputs=[text_input, file_input],
                    outputs=[log_out, plot_out, download_btn, spec_preview, docs_out])

if __name__ == "__main__":
    demo.launch(server_name='127.0.0.1', server_port=7882, show_api=False)
