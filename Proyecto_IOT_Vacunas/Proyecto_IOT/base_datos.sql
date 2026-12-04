CREATE DATABASE MonitoreoIoT;
GO

USE MonitoreoIoT;
GO

CREATE TABLE LecturasSensores (
    id INT IDENTITY(1,1) PRIMARY KEY,
    dispositivo_id VARCHAR(50) NOT NULL,
    temperatura FLOAT NOT NULL,
    puerta_abierta BIT NOT NULL,
    fecha_hora DATETIME NOT NULL DEFAULT GETDATE()
);
GO