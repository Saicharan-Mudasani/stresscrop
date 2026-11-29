-- MySQL dump 10.13  Distrib 8.0.46, for Win64 (x86_64)
--
-- Host: localhost    Database: cropcare_db
-- ------------------------------------------------------
-- Server version	8.0.46

/*!40101 SET @OLD_CHARACTER_SET_CLIENT=@@CHARACTER_SET_CLIENT */;
/*!40101 SET @OLD_CHARACTER_SET_RESULTS=@@CHARACTER_SET_RESULTS */;
/*!40101 SET @OLD_COLLATION_CONNECTION=@@COLLATION_CONNECTION */;
/*!50503 SET NAMES utf8mb4 */;
/*!40103 SET @OLD_TIME_ZONE=@@TIME_ZONE */;
/*!40103 SET TIME_ZONE='+00:00' */;
/*!40014 SET @OLD_UNIQUE_CHECKS=@@UNIQUE_CHECKS, UNIQUE_CHECKS=0 */;
/*!40014 SET @OLD_FOREIGN_KEY_CHECKS=@@FOREIGN_KEY_CHECKS, FOREIGN_KEY_CHECKS=0 */;
/*!40101 SET @OLD_SQL_MODE=@@SQL_MODE, SQL_MODE='NO_AUTO_VALUE_ON_ZERO' */;
/*!40111 SET @OLD_SQL_NOTES=@@SQL_NOTES, SQL_NOTES=0 */;

--
-- Current Database: `cropcare_db`
--

CREATE DATABASE /*!32312 IF NOT EXISTS*/ `cropcare_db` /*!40100 DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci */ /*!80016 DEFAULT ENCRYPTION='N' */;

USE `cropcare_db`;

--
-- Table structure for table `analysis_reports`
--

DROP TABLE IF EXISTS `analysis_reports`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `analysis_reports` (
  `report_id` int NOT NULL AUTO_INCREMENT,
  `field_id` int NOT NULL,
  `observation_id` int NOT NULL,
  `predicted_stress_risk` varchar(30) COLLATE utf8mb4_unicode_ci NOT NULL,
  `predicted_stress_index` decimal(5,3) NOT NULL,
  `irrigation_priority_score` decimal(5,1) NOT NULL,
  `irrigation_priority_category` varchar(40) COLLATE utf8mb4_unicode_ci NOT NULL,
  `analyzed_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`report_id`),
  KEY `idx_rep_field_date` (`field_id`,`analyzed_at` DESC,`report_id` DESC),
  KEY `fk_rep_observation` (`observation_id`),
  CONSTRAINT `fk_rep_field` FOREIGN KEY (`field_id`) REFERENCES `fields` (`field_id`) ON DELETE CASCADE,
  CONSTRAINT `fk_rep_observation` FOREIGN KEY (`observation_id`) REFERENCES `field_observations` (`observation_id`) ON DELETE CASCADE
) ENGINE=InnoDB AUTO_INCREMENT=59 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `analysis_reports`
--

LOCK TABLES `analysis_reports` WRITE;
/*!40000 ALTER TABLE `analysis_reports` DISABLE KEYS */;
INSERT INTO `analysis_reports` VALUES (1,1,2,'High',0.598,69.2,'High Priority','2026-11-25 04:52:47'),(2,2,4,'Low',0.056,13.5,'Low Priority','2026-11-25 04:52:49'),(3,3,6,'High',0.534,62.6,'High Priority','2026-11-25 04:52:50'),(4,4,8,'Low',0.035,10.0,'Low Priority','2026-11-25 04:52:51'),(5,5,10,'Moderate',0.408,48.7,'Moderate Priority','2026-11-25 04:52:53'),(6,6,12,'High',0.616,71.5,'High Priority','2026-11-25 04:52:54'),(7,7,14,'Low',0.128,20.6,'Low Priority','2026-11-25 04:52:55'),(8,8,16,'High',0.552,63.8,'High Priority','2026-11-25 04:52:56'),(9,9,18,'Moderate',0.249,32.9,'Moderate Priority','2026-11-25 04:52:58'),(10,10,20,'Moderate',0.419,50.3,'High Priority','2026-11-25 04:52:59'),(11,11,22,'Low',0.013,7.3,'Low Priority','2026-11-25 04:53:02'),(12,12,24,'High',0.619,72.1,'High Priority','2026-11-25 04:53:04'),(13,13,26,'Low',0.118,19.2,'Low Priority','2026-11-25 04:53:14'),(14,14,28,'Moderate',0.416,49.7,'Moderate Priority','2026-11-25 04:53:19'),(15,15,30,'High',0.605,71.3,'High Priority','2026-11-25 04:53:23'),(16,16,32,'Moderate',0.440,52.4,'High Priority','2026-11-25 04:53:28'),(17,17,34,'High',0.517,59.8,'High Priority','2026-11-25 04:53:32'),(18,18,36,'Low',0.175,25.3,'Moderate Priority','2026-11-25 04:53:36'),(19,11,22,'Low',0.013,7.3,'Low Priority','2026-11-25 04:58:38'),(20,12,24,'High',0.619,72.1,'High Priority','2026-11-25 04:58:39'),(21,13,26,'Low',0.118,19.2,'Low Priority','2026-11-25 04:58:40'),(22,12,24,'High',0.619,72.1,'High Priority','2026-11-25 04:58:42'),(23,1,2,'High',0.598,69.2,'High Priority','2026-11-25 05:04:13'),(24,2,4,'Low',0.056,13.5,'Low Priority','2026-11-25 05:04:13'),(25,3,6,'High',0.534,62.6,'High Priority','2026-11-25 05:04:13'),(26,4,8,'Low',0.035,10.0,'Low Priority','2026-11-25 05:04:13'),(27,5,10,'Moderate',0.408,48.7,'Moderate Priority','2026-11-25 05:04:13'),(28,6,12,'High',0.616,71.5,'High Priority','2026-11-25 05:04:13'),(29,7,14,'Low',0.128,20.6,'Low Priority','2026-11-25 05:04:13'),(30,8,16,'High',0.552,63.8,'High Priority','2026-11-25 05:04:13'),(31,9,18,'Moderate',0.249,32.9,'Moderate Priority','2026-11-25 05:04:13'),(32,10,20,'Moderate',0.419,50.3,'High Priority','2026-11-25 05:04:13'),(33,11,22,'Low',0.013,7.3,'Low Priority','2026-11-25 05:04:14'),(34,12,24,'High',0.619,72.1,'High Priority','2026-11-25 05:04:14'),(35,13,26,'Low',0.118,19.2,'Low Priority','2026-11-25 05:04:14'),(36,14,28,'Moderate',0.416,49.7,'Moderate Priority','2026-11-25 05:04:14'),(37,15,30,'High',0.605,71.3,'High Priority','2026-11-25 05:04:14'),(38,16,32,'Moderate',0.440,52.4,'High Priority','2026-11-25 05:04:14'),(39,17,34,'High',0.517,59.8,'High Priority','2026-11-25 05:04:14'),(40,18,36,'Low',0.175,25.3,'Moderate Priority','2026-11-25 05:04:14'),(41,1,2,'High',0.598,69.2,'High Priority','2026-11-25 05:05:02'),(42,2,4,'Low',0.056,13.5,'Low Priority','2026-11-25 05:05:02'),(43,3,6,'High',0.534,62.6,'High Priority','2026-11-25 05:05:02'),(44,4,8,'Low',0.035,10.0,'Low Priority','2026-11-25 05:05:02'),(45,5,10,'Moderate',0.408,48.7,'Moderate Priority','2026-11-25 05:05:02'),(46,6,12,'High',0.616,71.5,'High Priority','2026-11-25 05:05:02'),(47,7,14,'Low',0.128,20.6,'Low Priority','2026-11-25 05:05:02'),(48,8,16,'High',0.552,63.8,'High Priority','2026-11-25 05:05:02'),(49,9,18,'Moderate',0.249,32.9,'Moderate Priority','2026-11-25 05:05:02'),(50,10,20,'Moderate',0.419,50.3,'High Priority','2026-11-25 05:05:02'),(51,11,22,'Low',0.013,7.3,'Low Priority','2026-11-25 05:05:02'),(52,12,24,'High',0.619,72.1,'High Priority','2026-11-25 05:05:02'),(53,13,26,'Low',0.118,19.2,'Low Priority','2026-11-25 05:05:02'),(54,14,28,'Moderate',0.416,49.7,'Moderate Priority','2026-11-25 05:05:02'),(55,15,30,'High',0.605,71.3,'High Priority','2026-11-25 05:05:02'),(56,16,32,'Moderate',0.440,52.4,'High Priority','2026-11-25 05:05:02'),(57,17,34,'High',0.517,59.8,'High Priority','2026-11-25 05:05:02'),(58,18,36,'Low',0.175,25.3,'Moderate Priority','2026-11-25 05:05:02');
/*!40000 ALTER TABLE `analysis_reports` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `districts`
--

DROP TABLE IF EXISTS `districts`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `districts` (
  `district_id` int NOT NULL AUTO_INCREMENT,
  `state_id` int NOT NULL,
  `district_name` varchar(100) COLLATE utf8mb4_unicode_ci NOT NULL,
  PRIMARY KEY (`district_id`),
  UNIQUE KEY `uq_district_state` (`state_id`,`district_name`),
  CONSTRAINT `fk_districts_state` FOREIGN KEY (`state_id`) REFERENCES `states` (`state_id`) ON DELETE CASCADE
) ENGINE=InnoDB AUTO_INCREMENT=5 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `districts`
--

LOCK TABLES `districts` WRITE;
/*!40000 ALTER TABLE `districts` DISABLE KEYS */;
INSERT INTO `districts` VALUES (2,1,'Mahabubnagar'),(1,1,'Rangareddy'),(4,2,'Anantapur'),(3,2,'Guntur');
/*!40000 ALTER TABLE `districts` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `farmers`
--

DROP TABLE IF EXISTS `farmers`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `farmers` (
  `farmer_id` int NOT NULL AUTO_INCREMENT,
  `farmer_name` varchar(150) COLLATE utf8mb4_unicode_ci NOT NULL,
  `phone` varchar(20) COLLATE utf8mb4_unicode_ci NOT NULL,
  `village_id` int NOT NULL,
  PRIMARY KEY (`farmer_id`),
  KEY `fk_farmers_village` (`village_id`),
  CONSTRAINT `fk_farmers_village` FOREIGN KEY (`village_id`) REFERENCES `villages` (`village_id`) ON DELETE CASCADE
) ENGINE=InnoDB AUTO_INCREMENT=13 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `farmers`
--

LOCK TABLES `farmers` WRITE;
/*!40000 ALTER TABLE `farmers` DISABLE KEYS */;
INSERT INTO `farmers` VALUES (1,'Ramesh Reddy','9848011201',1),(2,'Lakshmi Narayana','9848011202',1),(3,'Srinivas Goud','9848011203',2),(4,'Padma Kumari','9848011204',3),(5,'Venkatesh Yadav','9848011205',4),(6,'Anjaneyulu K','9848011206',5),(7,'Swathi Devi','9848011207',6),(8,'Subba Rao M','9848011208',7),(9,'Koteswara Rao','9848011209',8),(10,'Nagamani P','9848011210',9),(11,'Mallikarjuna B','9848011211',10),(12,'Saritha Devi','9848011212',10);
/*!40000 ALTER TABLE `farmers` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `field_observations`
--

DROP TABLE IF EXISTS `field_observations`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `field_observations` (
  `observation_id` int NOT NULL AUTO_INCREMENT,
  `field_id` int NOT NULL,
  `observation_date` date NOT NULL,
  `soil_moisture_m3_m3` decimal(6,3) NOT NULL,
  `soil_temperature_c` decimal(5,2) NOT NULL,
  `air_temperature_c` decimal(5,2) NOT NULL,
  `relative_humidity_pct` decimal(5,2) NOT NULL,
  `rainfall_mm_day` decimal(6,2) NOT NULL,
  `et0_mm_day` decimal(5,2) NOT NULL,
  `actual_et_mm_day` decimal(5,2) NOT NULL,
  `ndvi` decimal(5,3) NOT NULL,
  `soil_ph` decimal(4,2) NOT NULL,
  `soil_organic_carbon_pct` decimal(5,2) NOT NULL,
  `nitrogen_kg_ha` decimal(6,2) NOT NULL,
  `phosphorus_kg_ha` decimal(6,2) NOT NULL,
  `potassium_kg_ha` decimal(6,2) NOT NULL,
  `electrical_conductivity_ds_m` decimal(5,2) NOT NULL,
  `irrigated_in_last_7_days` tinyint(1) NOT NULL DEFAULT '0',
  `created_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`observation_id`),
  KEY `idx_obs_field_date` (`field_id`,`observation_date` DESC,`observation_id` DESC),
  CONSTRAINT `fk_obs_field` FOREIGN KEY (`field_id`) REFERENCES `fields` (`field_id`) ON DELETE CASCADE
) ENGINE=InnoDB AUTO_INCREMENT=37 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `field_observations`
--

LOCK TABLES `field_observations` WRITE;
/*!40000 ALTER TABLE `field_observations` DISABLE KEYS */;
INSERT INTO `field_observations` VALUES (1,1,'2026-11-10',0.138,28.40,34.50,58.00,2.10,5.10,3.60,0.640,7.40,0.65,195.00,26.00,245.00,0.72,0,'2026-11-25 04:49:49'),(2,1,'2026-11-24',0.068,31.80,39.80,44.00,0.40,6.10,1.85,0.495,7.42,0.64,178.00,24.50,240.00,0.85,0,'2026-11-25 04:49:49'),(3,2,'2026-11-10',0.215,25.20,29.80,66.00,4.50,4.40,4.05,0.745,6.80,0.78,235.00,32.00,280.00,0.55,1,'2026-11-25 04:49:49'),(4,2,'2026-11-24',0.228,24.60,28.90,68.50,5.20,4.25,3.98,0.772,6.82,0.79,240.00,33.10,285.00,0.52,1,'2026-11-25 04:49:49'),(5,3,'2026-11-10',0.145,27.90,33.20,56.00,1.80,4.95,3.45,0.625,6.95,0.52,185.00,28.00,220.00,0.62,0,'2026-11-25 04:49:49'),(6,3,'2026-11-24',0.089,30.50,38.40,46.50,0.80,5.75,2.25,0.528,6.98,0.51,172.00,26.40,215.00,0.68,0,'2026-11-25 04:49:49'),(7,4,'2026-11-10',0.268,24.10,28.40,76.00,6.10,4.10,3.92,0.815,6.75,0.94,262.00,35.00,310.00,0.48,1,'2026-11-25 04:49:49'),(8,4,'2026-11-24',0.255,24.80,29.20,74.00,4.20,4.30,4.08,0.828,6.74,0.95,258.00,34.50,308.00,0.49,1,'2026-11-25 04:49:49'),(9,5,'2026-11-10',0.176,26.80,33.00,54.00,1.50,5.05,3.85,0.685,6.65,0.72,210.00,29.00,265.00,0.64,1,'2026-11-25 04:49:49'),(10,5,'2026-11-24',0.142,28.90,36.80,47.00,0.60,5.65,3.40,0.630,6.68,0.71,202.00,28.00,260.00,0.70,1,'2026-11-25 04:49:49'),(11,6,'2026-11-10',0.118,29.60,36.10,51.00,1.20,5.45,2.95,0.580,6.55,0.48,168.00,22.00,210.00,0.78,0,'2026-11-25 04:49:49'),(12,6,'2026-11-24',0.058,32.90,40.40,41.50,0.25,6.20,1.55,0.468,6.52,0.47,155.00,20.50,205.00,0.88,0,'2026-11-25 04:49:49'),(13,7,'2026-11-10',0.224,24.50,29.50,65.00,3.80,4.35,3.95,0.752,6.90,0.85,242.00,31.50,290.00,0.50,1,'2026-11-25 04:49:49'),(14,7,'2026-11-24',0.218,25.00,30.20,63.50,2.90,4.45,3.92,0.764,6.91,0.85,238.00,31.00,288.00,0.51,1,'2026-11-25 04:49:49'),(15,8,'2026-11-10',0.140,26.20,35.40,55.00,3.40,4.90,3.30,0.590,6.20,0.44,165.00,30.00,295.00,0.96,1,'2026-11-25 04:49:49'),(16,8,'2026-11-24',0.088,28.40,40.80,46.00,1.10,5.40,2.15,0.448,6.15,0.41,152.00,29.20,290.00,1.12,0,'2026-11-25 04:49:49'),(17,9,'2026-11-10',0.192,26.00,31.20,60.00,2.40,4.60,3.80,0.695,7.10,0.62,212.00,27.50,248.00,0.58,1,'2026-11-25 04:49:49'),(18,9,'2026-11-24',0.184,26.50,32.40,57.50,1.90,4.75,3.72,0.678,7.12,0.61,206.00,27.00,244.00,0.60,1,'2026-11-25 04:49:49'),(19,10,'2026-11-10',0.165,27.20,33.80,56.00,2.10,5.05,3.65,0.662,7.60,0.70,205.00,28.00,270.00,0.74,1,'2026-11-25 04:49:49'),(20,10,'2026-11-24',0.132,29.10,36.20,49.50,0.95,5.55,3.12,0.608,7.62,0.69,198.00,27.20,266.00,0.79,0,'2026-11-25 04:49:49'),(21,11,'2026-11-10',0.274,23.80,28.10,78.00,7.20,4.05,3.90,0.835,6.80,0.98,268.00,36.00,320.00,0.46,1,'2026-11-25 04:49:49'),(22,11,'2026-11-24',0.262,24.30,28.80,75.50,5.40,4.20,4.02,0.842,6.81,0.99,265.00,35.80,318.00,0.47,1,'2026-11-25 04:49:49'),(23,12,'2026-11-10',0.095,26.80,36.80,53.00,2.50,5.60,2.65,0.560,6.85,0.70,196.00,29.00,258.00,0.52,0,'2026-11-25 04:49:49'),(24,12,'2026-11-24',0.045,29.40,40.60,48.00,1.15,6.31,1.14,0.492,6.87,0.71,191.70,28.30,255.90,0.45,0,'2026-11-25 04:49:49'),(25,13,'2026-11-10',0.236,24.90,29.40,71.00,4.80,4.30,3.95,0.768,6.95,0.88,245.00,33.00,300.00,0.53,1,'2026-11-25 04:49:49'),(26,13,'2026-11-24',0.222,25.40,30.10,69.00,3.60,4.40,3.90,0.750,6.94,0.87,241.00,32.50,298.00,0.54,1,'2026-11-25 04:49:49'),(27,14,'2026-11-10',0.168,27.10,34.00,55.00,1.90,5.10,3.60,0.655,7.50,0.74,215.00,30.00,275.00,0.71,1,'2026-11-25 04:49:49'),(28,14,'2026-11-24',0.136,29.00,37.10,48.50,0.85,5.70,3.05,0.598,7.52,0.73,208.00,29.20,270.00,0.76,0,'2026-11-25 04:49:49'),(29,15,'2026-11-10',0.088,30.80,35.90,64.00,1.10,5.20,3.10,0.548,7.14,0.34,260.00,23.00,300.00,0.48,0,'2026-11-25 04:49:49'),(30,15,'2026-11-24',0.045,33.20,38.90,52.00,0.47,5.89,1.79,0.484,7.15,0.32,253.40,22.10,296.80,0.51,0,'2026-11-25 04:49:49'),(31,16,'2026-11-10',0.158,28.10,33.50,54.00,1.60,5.00,3.55,0.642,6.75,0.55,192.00,26.50,238.00,0.65,1,'2026-11-25 04:49:49'),(32,16,'2026-11-24',0.126,30.20,36.40,47.00,0.70,5.60,2.95,0.585,6.78,0.54,184.00,25.80,232.00,0.72,0,'2026-11-25 04:49:49'),(33,17,'2026-11-10',0.142,27.80,35.60,52.00,2.10,5.15,3.30,0.620,6.52,0.68,190.00,29.00,325.00,0.92,1,'2026-11-25 04:49:49'),(34,17,'2026-11-24',0.105,29.90,39.80,43.90,0.90,5.85,2.45,0.555,6.50,0.66,184.10,28.10,320.30,1.00,0,'2026-11-25 04:49:49'),(35,18,'2026-11-10',0.212,25.80,30.50,62.00,3.20,4.45,3.88,0.735,7.35,0.80,228.00,31.00,282.00,0.60,1,'2026-11-25 04:49:49'),(36,18,'2026-11-24',0.205,26.20,31.10,60.50,2.80,4.55,3.85,0.724,7.36,0.79,224.00,30.60,279.00,0.61,1,'2026-11-25 04:49:49');
/*!40000 ALTER TABLE `field_observations` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `fields`
--

DROP TABLE IF EXISTS `fields`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `fields` (
  `field_id` int NOT NULL AUTO_INCREMENT,
  `farmer_id` int NOT NULL,
  `field_name` varchar(150) COLLATE utf8mb4_unicode_ci NOT NULL,
  `area_acres` decimal(8,2) NOT NULL,
  `crop_type` varchar(50) COLLATE utf8mb4_unicode_ci NOT NULL,
  `soil_type` varchar(50) COLLATE utf8mb4_unicode_ci NOT NULL,
  `irrigation_method` varchar(50) COLLATE utf8mb4_unicode_ci NOT NULL,
  `growth_stage` varchar(50) COLLATE utf8mb4_unicode_ci NOT NULL,
  PRIMARY KEY (`field_id`),
  KEY `fk_fields_farmer` (`farmer_id`),
  CONSTRAINT `fk_fields_farmer` FOREIGN KEY (`farmer_id`) REFERENCES `farmers` (`farmer_id`) ON DELETE CASCADE
) ENGINE=InnoDB AUTO_INCREMENT=19 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `fields`
--

LOCK TABLES `fields` WRITE;
/*!40000 ALTER TABLE `fields` DISABLE KEYS */;
INSERT INTO `fields` VALUES (1,1,'Aloor North Plot A',3.50,'Cotton','Black','Rainfed','Flowering'),(2,1,'Aloor Borewell Block',2.20,'Maize','Red','Borewell','Vegetative'),(3,2,'Aloor East Groundnut',4.00,'Groundnut','Sandy','Rainfed','Fruiting'),(4,3,'Shabad Tank Command',5.10,'Paddy','Alluvial','Canal','Flowering'),(5,3,'Shabad Dryland Ridge',2.80,'Chilli','Red','Drip','Fruiting'),(6,4,'Burgula Red Soil Plot',3.25,'Cotton','Red','Rainfed','Flowering'),(7,5,'Farooqnagar Drip Block',2.50,'Chilli','Loamy','Drip','Vegetative'),(8,6,'Polepally Maize Terrace',4.40,'Maize','Loamy','Rainfed','Vegetative'),(9,6,'Polepally Well Plot',1.90,'Groundnut','Sandy','Borewell','Maturity'),(10,7,'Gangapur Cotton Basin',5.50,'Cotton','Black','Sprinkler','Fruiting'),(11,8,'Angalakuduru Canal West',6.00,'Paddy','Alluvial','Canal','Flowering'),(12,8,'Angalakuduru Chilli Plot',2.40,'Chilli','Red','Rainfed','Fruiting'),(13,9,'Pedaravuru Paddy South',4.80,'Paddy','Loamy','Canal','Maturity'),(14,10,'Nidamarru Chilli East',3.10,'Chilli','Black','Sprinkler','Fruiting'),(15,11,'Kambadur Dry Groundnut',4.60,'Groundnut','Loamy','Rainfed','Vegetative'),(16,11,'Kambadur Borewell Maize',2.75,'Maize','Sandy','Borewell','Flowering'),(17,12,'Kambadur Red Groundnut',3.90,'Groundnut','Red','Sprinkler','Fruiting'),(18,12,'Kambadur Drip Cotton',3.00,'Cotton','Black','Drip','Maturity');
/*!40000 ALTER TABLE `fields` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `mandals`
--

DROP TABLE IF EXISTS `mandals`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `mandals` (
  `mandal_id` int NOT NULL AUTO_INCREMENT,
  `district_id` int NOT NULL,
  `mandal_name` varchar(100) COLLATE utf8mb4_unicode_ci NOT NULL,
  PRIMARY KEY (`mandal_id`),
  UNIQUE KEY `uq_mandal_district` (`district_id`,`mandal_name`),
  CONSTRAINT `fk_mandals_district` FOREIGN KEY (`district_id`) REFERENCES `districts` (`district_id`) ON DELETE CASCADE
) ENGINE=InnoDB AUTO_INCREMENT=7 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `mandals`
--

LOCK TABLES `mandals` WRITE;
/*!40000 ALTER TABLE `mandals` DISABLE KEYS */;
INSERT INTO `mandals` VALUES (1,1,'Chevella'),(2,1,'Shadnagar'),(3,2,'Jadcherla'),(5,3,'Mangalagiri'),(4,3,'Tenali'),(6,4,'Kalyandurg');
/*!40000 ALTER TABLE `mandals` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `states`
--

DROP TABLE IF EXISTS `states`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `states` (
  `state_id` int NOT NULL AUTO_INCREMENT,
  `state_name` varchar(100) COLLATE utf8mb4_unicode_ci NOT NULL,
  PRIMARY KEY (`state_id`),
  UNIQUE KEY `state_name` (`state_name`)
) ENGINE=InnoDB AUTO_INCREMENT=3 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `states`
--

LOCK TABLES `states` WRITE;
/*!40000 ALTER TABLE `states` DISABLE KEYS */;
INSERT INTO `states` VALUES (2,'Andhra Pradesh'),(1,'Telangana');
/*!40000 ALTER TABLE `states` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `villages`
--

DROP TABLE IF EXISTS `villages`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `villages` (
  `village_id` int NOT NULL AUTO_INCREMENT,
  `mandal_id` int NOT NULL,
  `village_name` varchar(100) COLLATE utf8mb4_unicode_ci NOT NULL,
  PRIMARY KEY (`village_id`),
  UNIQUE KEY `uq_village_mandal` (`mandal_id`,`village_name`),
  CONSTRAINT `fk_villages_mandal` FOREIGN KEY (`mandal_id`) REFERENCES `mandals` (`mandal_id`) ON DELETE CASCADE
) ENGINE=InnoDB AUTO_INCREMENT=11 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `villages`
--

LOCK TABLES `villages` WRITE;
/*!40000 ALTER TABLE `villages` DISABLE KEYS */;
INSERT INTO `villages` VALUES (1,1,'Aloor'),(2,1,'Shabad'),(3,2,'Burgula'),(4,2,'Farooqnagar'),(6,3,'Gangapur'),(5,3,'Polepally'),(7,4,'Angalakuduru'),(8,4,'Pedaravuru'),(9,5,'Nidamarru'),(10,6,'Kambadur');
/*!40000 ALTER TABLE `villages` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Dumping routines for database 'cropcare_db'
--
/*!40103 SET TIME_ZONE=@OLD_TIME_ZONE */;

/*!40101 SET SQL_MODE=@OLD_SQL_MODE */;
/*!40014 SET FOREIGN_KEY_CHECKS=@OLD_FOREIGN_KEY_CHECKS */;
/*!40014 SET UNIQUE_CHECKS=@OLD_UNIQUE_CHECKS */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40101 SET CHARACTER_SET_RESULTS=@OLD_CHARACTER_SET_RESULTS */;
/*!40101 SET COLLATION_CONNECTION=@OLD_COLLATION_CONNECTION */;
/*!40111 SET SQL_NOTES=@OLD_SQL_NOTES */;

-- Dump completed on 2026-11-27 10:04:59
